"""Post generation task manager (singleton)."""
import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, Set, Optional, List
from fastapi import WebSocket
from backend.app.models.post_generation import (
    PostProgressUpdate,
    PostCompleted,
    PostError,
    PostCancelled,
    PostGenerationStage,
    STAGE_NAMES,
)
import logging

logger = logging.getLogger(__name__)


class PostGenerationTask:
    """A single post generation task."""

    def __init__(self, task_id: str, user_id: str, operation: str, request_data: dict):
        self.task_id = task_id
        self.user_id = user_id
        self.operation = operation  # "generate" or "regenerate"
        self.request_data = request_data
        self.created_at = datetime.utcnow()
        self.websockets: Set[WebSocket] = set()
        self.logs: List[dict] = []
        self.result: Optional[dict] = None  # {post, logs}
        self.cancelled = False
        self.status = "pending"  # pending, processing, completed, failed, cancelled
        self.stage: Optional[str] = None
        self.stage_name: Optional[str] = None
        self.progress_percent: int = 0

    def is_expired(self, ttl_hours: int = 1) -> bool:
        return datetime.utcnow() - self.created_at > timedelta(hours=ttl_hours)


class PostGenerationManager:
    """Manager for post generation tasks."""

    def __init__(self):
        self.tasks: Dict[str, PostGenerationTask] = {}
        self._lock = asyncio.Lock()

    def create_task(self, user_id: str, operation: str, request_data: dict) -> str:
        task_id = str(uuid.uuid4())
        task = PostGenerationTask(task_id, user_id, operation, request_data)
        self.tasks[task_id] = task
        logger.info(f"Created post generation task {task_id} ({operation}) for user {user_id}")
        return task_id

    async def add_websocket(self, task_id: str, websocket: WebSocket) -> bool:
        max_retries = 3
        retry_delay = 0.2

        for attempt in range(max_retries):
            if task_id in self.tasks:
                async with self._lock:
                    if task_id in self.tasks:
                        self.tasks[task_id].websockets.add(websocket)
                        logger.info(f"WebSocket connected to post task {task_id}")

                # Send current state to newly connected WS
                task = self.tasks.get(task_id)
                if task:
                    try:
                        if task.status == "completed" and task.result:
                            await websocket.send_json(PostCompleted(
                                task_id=task_id,
                                result=task.result,
                            ).dict())
                        elif task.status == "failed":
                            await websocket.send_json(PostError(
                                task_id=task_id,
                                error="Task failed",
                                logs=task.logs,
                            ).dict())
                        elif task.status == "cancelled":
                            await websocket.send_json(PostCancelled(
                                task_id=task_id,
                            ).dict())
                        elif task.stage:
                            await websocket.send_json(PostProgressUpdate(
                                task_id=task_id,
                                stage=task.stage,
                                stage_name=task.stage_name or "",
                                progress_percent=task.progress_percent,
                                message=task.stage_name or "Обработка...",
                            ).dict())
                    except Exception as e:
                        logger.error(f"Error sending initial state to WS: {e}")

                return True

            if attempt < max_retries - 1:
                await asyncio.sleep(retry_delay)

        logger.warning(f"Post task {task_id} not found after {max_retries} attempts")
        return False

    async def remove_websocket(self, task_id: str, websocket: WebSocket):
        if task_id in self.tasks:
            async with self._lock:
                self.tasks[task_id].websockets.discard(websocket)

    async def send_progress(
        self,
        task_id: str,
        stage: PostGenerationStage,
        progress_percent: int,
        message: str,
        log_entry: Optional[dict] = None,
    ):
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]
        task.status = "processing"
        task.stage = stage.value
        task.stage_name = STAGE_NAMES.get(stage, "")
        task.progress_percent = progress_percent

        if log_entry:
            task.logs.append(log_entry)

        update = PostProgressUpdate(
            task_id=task_id,
            stage=stage.value,
            stage_name=STAGE_NAMES.get(stage, ""),
            progress_percent=progress_percent,
            message=message,
            log_entry=log_entry,
        )

        await self._broadcast(task, update.dict())

    async def send_result(self, task_id: str, post: str, logs: list):
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]
        task.status = "completed"
        task.result = {"post": post, "logs": logs}
        task.progress_percent = 100

        completed = PostCompleted(
            task_id=task_id,
            result=task.result,
        )

        await self._broadcast(task, completed.dict())

    async def send_error(self, task_id: str, error: str, logs: list):
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]
        task.status = "failed"
        task.logs = logs

        error_msg = PostError(
            task_id=task_id,
            error=error,
            logs=logs,
        )

        await self._broadcast(task, error_msg.dict())

    def cancel_task(self, task_id: str):
        if task_id in self.tasks:
            self.tasks[task_id].cancelled = True
            self.tasks[task_id].status = "cancelled"
            logger.info(f"Post task {task_id} cancelled")

    def is_cancelled(self, task_id: str) -> bool:
        if task_id not in self.tasks:
            return False
        return self.tasks[task_id].cancelled

    def get_task(self, task_id: str) -> Optional[PostGenerationTask]:
        return self.tasks.get(task_id)

    async def _broadcast(self, task: PostGenerationTask, data: dict):
        disconnected = set()
        for ws in task.websockets:
            try:
                await ws.send_json(data)
            except Exception:
                disconnected.add(ws)
        for ws in disconnected:
            task.websockets.discard(ws)

    async def cleanup_expired_tasks(self, ttl_hours: int = 1):
        async with self._lock:
            expired = [
                tid for tid, task in self.tasks.items()
                if task.is_expired(ttl_hours) and not task.websockets
            ]
            for tid in expired:
                del self.tasks[tid]
                logger.info(f"Cleaned up expired post task {tid}")


# Global singleton
post_generation_manager = PostGenerationManager()


async def cleanup_post_tasks_background():
    """Background task to clean up expired post generation tasks."""
    while True:
        await asyncio.sleep(3600)
        await post_generation_manager.cleanup_expired_tasks()
