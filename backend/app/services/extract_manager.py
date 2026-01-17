"""Extract task manager."""
import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, Set, Optional
from fastapi import WebSocket
from backend.app.models.extract import (
    ProgressUpdate,
    ExtractStage,
    ExtractResult,
    ExtractError
)
import logging

logger = logging.getLogger(__name__)


class ExtractTask:
    """Задача обработки выжимки."""

    def __init__(self, task_id: str):
        self.task_id = task_id
        self.created_at = datetime.utcnow()
        self.websockets: Set[WebSocket] = set()
        self.current_stage = ExtractStage.READING_FILE
        self.progress_percent = 0
        self.cancelled = False
        self.result: Optional[ExtractResult] = None
        self.error: Optional[str] = None
        self.file_info: Dict = {}

    def is_expired(self, ttl_hours: int = 1) -> bool:
        """Проверить, истек ли TTL задачи."""
        return datetime.utcnow() - self.created_at > timedelta(hours=ttl_hours)


class ExtractManager:
    """Менеджер задач обработки выжимки."""

    def __init__(self):
        self.tasks: Dict[str, ExtractTask] = {}
        self._lock = asyncio.Lock()

    def create_task(self, filename: str, file_size: int, extract_type: str) -> str:
        """Создать новую задачу."""
        task_id = str(uuid.uuid4())
        task = ExtractTask(task_id)
        task.file_info = {
            "filename": filename,
            "file_size": file_size,
            "extract_type": extract_type
        }
        self.tasks[task_id] = task
        logger.info(f"Created extract task {task_id} for file {filename}, type: {extract_type}")
        return task_id

    async def add_websocket(self, task_id: str, websocket: WebSocket) -> bool:
        """Добавить WebSocket к задаче."""
        max_retries = 3
        retry_delay = 0.1

        for attempt in range(max_retries):
            if task_id in self.tasks:
                async with self._lock:
                    if task_id in self.tasks:
                        self.tasks[task_id].websockets.add(websocket)
                        logger.info(f"WebSocket connected to extract task {task_id}")
                        return True

            if attempt < max_retries - 1:
                await asyncio.sleep(retry_delay)

        logger.warning(f"Extract task {task_id} not found")
        return False

    async def remove_websocket(self, task_id: str, websocket: WebSocket):
        """Удалить WebSocket из задачи."""
        if task_id in self.tasks:
            async with self._lock:
                self.tasks[task_id].websockets.discard(websocket)
                logger.info(f"WebSocket disconnected from extract task {task_id}")

    async def send_progress(self, task_id: str, update: ProgressUpdate):
        """Отправить прогресс всем подключенным WebSocket."""
        if task_id not in self.tasks:
            logger.warning(f"Extract task {task_id} not found for progress update")
            return

        task = self.tasks[task_id]

        # Обновляем состояние задачи
        task.current_stage = update.stage
        task.progress_percent = update.progress_percent

        # Отправляем обновление всем WebSocket
        disconnected = set()
        for ws in task.websockets:
            try:
                await ws.send_json({
                    "type": "progress",
                    "task_id": task_id,
                    "stage": update.stage.value,
                    "progress_percent": update.progress_percent,
                    "message": update.message
                })
                logger.debug(f"Sent progress to WebSocket: {update.stage.value} - {update.progress_percent}%")
            except Exception as e:
                logger.error(f"Error sending progress to WebSocket: {e}")
                disconnected.add(ws)

        # Удаляем отключенные WebSocket
        if disconnected:
            async with self._lock:
                task.websockets -= disconnected

    async def send_result(self, task_id: str, result: ExtractResult):
        """Отправить результат."""
        if task_id not in self.tasks:
            logger.warning(f"Extract task {task_id} not found for result")
            return

        task = self.tasks[task_id]
        task.result = result
        task.current_stage = ExtractStage.COMPLETED
        task.progress_percent = 100

        disconnected = set()
        for ws in task.websockets:
            try:
                await ws.send_json({
                    "type": "completed",
                    "task_id": task_id,
                    "result": result.result,
                    "original_filename": result.original_filename,
                    "extract_type": result.extract_type,
                    "success": result.success
                })
                logger.info(f"Sent result to WebSocket for task {task_id}")
            except Exception as e:
                logger.error(f"Error sending result to WebSocket: {e}")
                disconnected.add(ws)

        if disconnected:
            async with self._lock:
                task.websockets -= disconnected

    async def send_error(self, task_id: str, error: ExtractError):
        """Отправить ошибку."""
        if task_id not in self.tasks:
            logger.warning(f"Extract task {task_id} not found for error")
            return

        task = self.tasks[task_id]
        task.error = error.error
        task.current_stage = ExtractStage.FAILED

        disconnected = set()
        for ws in task.websockets:
            try:
                await ws.send_json({
                    "type": "error",
                    "task_id": task_id,
                    "stage": error.stage.value,
                    "error": error.error,
                    "error_code": error.error_code
                })
                logger.info(f"Sent error to WebSocket for task {task_id}")
            except Exception as e:
                logger.error(f"Error sending error to WebSocket: {e}")
                disconnected.add(ws)

        if disconnected:
            async with self._lock:
                task.websockets -= disconnected

    def cancel_task(self, task_id: str):
        """Отменить задачу."""
        if task_id in self.tasks:
            self.tasks[task_id].cancelled = True
            logger.info(f"Extract task {task_id} cancelled")

    def get_task_status(self, task_id: str) -> Optional[Dict]:
        """Получить статус задачи."""
        if task_id not in self.tasks:
            return None

        task = self.tasks[task_id]
        return {
            "task_id": task_id,
            "stage": task.current_stage.value,
            "progress_percent": task.progress_percent,
            "cancelled": task.cancelled,
            "error": task.error,
            "file_info": task.file_info,
            "result": task.result.dict() if task.result else None
        }

    async def cleanup_expired_tasks(self, ttl_hours: int = 1):
        """Удалить задачи с истекшим TTL."""
        async with self._lock:
            expired = [
                task_id for task_id, task in self.tasks.items()
                if task.is_expired(ttl_hours)
            ]
            for task_id in expired:
                del self.tasks[task_id]
                logger.info(f"Removed expired extract task {task_id}")


# Глобальный экземпляр менеджера
extract_manager = ExtractManager()
