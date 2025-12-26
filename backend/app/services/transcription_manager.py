"""Transcription task manager."""
import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, Set, Optional
from fastapi import WebSocket
from backend.app.models.transcription import (
    ProgressUpdate,
    TranscriptionStage,
    TranscriptionResult,
    TranscriptionError
)
import logging

logger = logging.getLogger(__name__)


class TranscriptionTask:
    """Задача транскрибации."""

    def __init__(self, task_id: str):
        self.task_id = task_id
        self.created_at = datetime.utcnow()
        self.websockets: Set[WebSocket] = set()
        self.current_stage = TranscriptionStage.STAGE_1_SPLITTING
        self.progress_percent = 0
        self.current_chunk: Optional[int] = None
        self.total_chunks: Optional[int] = None
        self.cancelled = False
        self.result: Optional[TranscriptionResult] = None
        self.error: Optional[str] = None
        self.file_info: Dict = {}

    def is_expired(self, ttl_hours: int = 1) -> bool:
        """Проверить, истек ли TTL задачи."""
        return datetime.utcnow() - self.created_at > timedelta(hours=ttl_hours)


class TranscriptionManager:
    """Менеджер задач транскрибации."""

    def __init__(self):
        self.tasks: Dict[str, TranscriptionTask] = {}
        self._lock = asyncio.Lock()

    def create_task(self, filename: str, file_size: int) -> str:
        """Создать новую задачу."""
        task_id = str(uuid.uuid4())
        task = TranscriptionTask(task_id)
        task.file_info = {
            "filename": filename,
            "file_size": file_size
        }
        self.tasks[task_id] = task
        logger.info(f"Created task {task_id} for file {filename}")
        return task_id

    async def add_websocket(self, task_id: str, websocket: WebSocket) -> bool:
        """Добавить WebSocket к задаче."""
        if task_id not in self.tasks:
            logger.warning(f"Task {task_id} not found")
            return False

        async with self._lock:
            self.tasks[task_id].websockets.add(websocket)
            logger.info(f"WebSocket connected to task {task_id}")
            return True

    async def remove_websocket(self, task_id: str, websocket: WebSocket):
        """Удалить WebSocket из задачи."""
        if task_id in self.tasks:
            async with self._lock:
                self.tasks[task_id].websockets.discard(websocket)
                logger.info(f"WebSocket disconnected from task {task_id}")

    async def send_progress(self, task_id: str, update: ProgressUpdate):
        """Отправить прогресс всем подключенным WebSocket."""
        if task_id not in self.tasks:
            logger.warning(f"[MANAGER] Task {task_id} not found for progress update (available tasks: {list(self.tasks.keys())})")
            return

        task = self.tasks[task_id]
        logger.info(f"[MANAGER] Task {task_id} has {len(task.websockets)} connected WebSockets")

        # Обновляем состояние задачи
        task.current_stage = update.stage
        task.progress_percent = update.progress_percent
        if update.current_chunk is not None:
            task.current_chunk = update.current_chunk
        if update.total_chunks is not None:
            task.total_chunks = update.total_chunks

        # Отправляем всем подключенным WebSocket
        disconnected = set()
        for ws in task.websockets:
            try:
                # Конвертируем datetime в строку для JSON сериализации
                update_dict = update.dict()
                if 'timestamp' in update_dict and isinstance(update_dict['timestamp'], datetime):
                    update_dict['timestamp'] = update_dict['timestamp'].isoformat()
                await ws.send_json(update_dict)
                logger.info(f"[MANAGER] Sent progress to task {task_id}: {update.stage.value} {update.progress_percent}%")
            except Exception as e:
                logger.error(f"[MANAGER] Error sending to WebSocket: {e}")
                disconnected.add(ws)

        # Удаляем отключенные WebSocket
        for ws in disconnected:
            task.websockets.discard(ws)

    async def send_result(self, task_id: str, result: TranscriptionResult):
        """Отправить результат."""
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]
        task.result = result

        for ws in task.websockets:
            try:
                result_dict = result.dict()
                if 'timestamp' in result_dict and isinstance(result_dict['timestamp'], datetime):
                    result_dict['timestamp'] = result_dict['timestamp'].isoformat()
                await ws.send_json(result_dict)
                logger.info(f"Sent result to task {task_id}")
            except Exception as e:
                logger.error(f"Error sending result: {e}")

    async def send_error(self, task_id: str, error: TranscriptionError):
        """Отправить ошибку."""
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]
        task.error = error.error

        for ws in task.websockets:
            try:
                error_dict = error.dict()
                if 'timestamp' in error_dict and isinstance(error_dict['timestamp'], datetime):
                    error_dict['timestamp'] = error_dict['timestamp'].isoformat()
                await ws.send_json(error_dict)
                logger.info(f"Sent error to task {task_id}: {error.error}")
            except Exception as e:
                logger.error(f"Error sending error message: {e}")

    def cancel_task(self, task_id: str):
        """Отменить задачу."""
        if task_id in self.tasks:
            self.tasks[task_id].cancelled = True
            logger.info(f"Task {task_id} cancelled")

    def is_cancelled(self, task_id: str) -> bool:
        """Проверить, отменена ли задача."""
        if task_id not in self.tasks:
            return False
        return self.tasks[task_id].cancelled

    async def cleanup_expired_tasks(self, ttl_hours: int = 1):
        """Очистить истекшие задачи."""
        async with self._lock:
            expired = [
                task_id for task_id, task in self.tasks.items()
                if task.is_expired(ttl_hours) and not task.websockets
            ]

            for task_id in expired:
                del self.tasks[task_id]
                logger.info(f"Cleaned up expired task {task_id}")


# Глобальный экземпляр
transcription_manager = TranscriptionManager()


# Background task для очистки
async def cleanup_task_background():
    """Фоновая задача для очистки истекших задач."""
    while True:
        await asyncio.sleep(3600)  # Каждый час
        await transcription_manager.cleanup_expired_tasks()
