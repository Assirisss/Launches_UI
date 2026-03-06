"""Scan task manager for auto-search channels."""
import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, Set, Optional
from fastapi import WebSocket
from backend.app.models.auto_search import (
    ScanProgressUpdate,
    ScanCompleted,
    ScanError,
    ScanCancelled
)
import logging

logger = logging.getLogger(__name__)


class ScanTask:
    """Scan task."""

    def __init__(self, task_id: str, user_id: str):
        self.task_id = task_id
        self.user_id = user_id
        self.created_at = datetime.utcnow()
        self.websockets: Set[WebSocket] = set()
        self.cancelled = False
        self.found_so_far = 0
        self.total_processed = 0
        self.last_message = ""
        self.last_channel = ""

    def is_expired(self, ttl_hours: int = 2) -> bool:
        """Check if task TTL has expired."""
        return datetime.utcnow() - self.created_at > timedelta(hours=ttl_hours)


class ScanManager:
    """Manager for scan tasks."""

    def __init__(self):
        self.tasks: Dict[str, ScanTask] = {}
        self._lock = asyncio.Lock()
        self._user_tasks: Dict[str, Set[str]] = {}  # user_id -> set of task_ids

    def create_task(self, user_id: str) -> str:
        """Create a new scan task."""
        # Check concurrent task limit (max 3 per user)
        user_task_ids = self._user_tasks.get(user_id, set())
        if len(user_task_ids) >= 3:
            raise ValueError("Maximum 3 concurrent scans per user")

        task_id = str(uuid.uuid4())
        task = ScanTask(task_id, user_id)
        self.tasks[task_id] = task

        # Track user tasks
        if user_id not in self._user_tasks:
            self._user_tasks[user_id] = set()
        self._user_tasks[user_id].add(task_id)

        logger.info(f"Created scan task {task_id} for user {user_id}")
        return task_id

    async def add_websocket(self, task_id: str, websocket: WebSocket) -> bool:
        """Add WebSocket to task. Sends current progress on reconnect."""
        # Check task existence with retry for race condition
        max_retries = 3
        retry_delay = 0.1

        for attempt in range(max_retries):
            if task_id in self.tasks:
                async with self._lock:
                    if task_id in self.tasks:  # Double check under lock
                        self.tasks[task_id].websockets.add(websocket)
                        logger.info(f"WebSocket connected to scan task {task_id} (attempt {attempt + 1})")

                # Send current progress to the newly connected WebSocket
                task = self.tasks.get(task_id)
                if task:
                    try:
                        await websocket.send_json({
                            "type": "progress",
                            "found_so_far": task.found_so_far,
                            "total_processed": task.total_processed,
                            "message": task.last_message or "Сканирование...",
                            "current_channel": task.last_channel
                        })
                    except Exception as e:
                        logger.error(f"Error sending initial progress to reconnected WebSocket: {e}")

                return True

            if attempt < max_retries - 1:
                logger.debug(f"Task {task_id} not found, retrying in {retry_delay}s (attempt {attempt + 1}/{max_retries})")
                await asyncio.sleep(retry_delay)

        # Log available tasks for debugging
        available_tasks = list(self.tasks.keys())
        logger.warning(f"Scan task {task_id} not found after {max_retries} attempts. Available tasks: {available_tasks}")
        return False

    async def remove_websocket(self, task_id: str, websocket: WebSocket):
        """Remove WebSocket from task."""
        if task_id in self.tasks:
            async with self._lock:
                self.tasks[task_id].websockets.discard(websocket)
                logger.info(f"WebSocket disconnected from scan task {task_id}")

    async def send_progress(self, task_id: str, update: ScanProgressUpdate):
        """Send progress update to all connected WebSockets."""
        if task_id not in self.tasks:
            logger.warning(f"[SCAN_MANAGER] Task {task_id} not found for progress update")
            return

        task = self.tasks[task_id]
        logger.info(f"[SCAN_MANAGER] Task {task_id} has {len(task.websockets)} connected WebSockets")

        # Update task state
        task.found_so_far = update.found_so_far
        task.total_processed = update.total_processed
        task.last_message = update.message
        task.last_channel = update.current_channel or ""

        # Send to all connected WebSockets
        disconnected = set()
        for ws in task.websockets:
            try:
                # Convert datetime to string for JSON serialization
                update_dict = update.dict()
                if 'timestamp' in update_dict and isinstance(update_dict['timestamp'], datetime):
                    update_dict['timestamp'] = update_dict['timestamp'].isoformat()
                await ws.send_json(update_dict)
                logger.info(f"[SCAN_MANAGER] Sent progress to task {task_id}: {update.message}")
            except Exception as e:
                logger.error(f"[SCAN_MANAGER] Error sending to WebSocket: {e}")
                disconnected.add(ws)

        # Remove disconnected WebSockets
        for ws in disconnected:
            task.websockets.discard(ws)

    async def send_completed(self, task_id: str, completed: ScanCompleted):
        """Send completion message."""
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]

        for ws in task.websockets:
            try:
                completed_dict = completed.dict()
                if 'timestamp' in completed_dict and isinstance(completed_dict['timestamp'], datetime):
                    completed_dict['timestamp'] = completed_dict['timestamp'].isoformat()
                await ws.send_json(completed_dict)
                logger.info(f"Sent completion to scan task {task_id}")
            except Exception as e:
                logger.error(f"Error sending completion: {e}")

    async def send_error(self, task_id: str, error: ScanError):
        """Send error message."""
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]

        for ws in task.websockets:
            try:
                error_dict = error.dict()
                if 'timestamp' in error_dict and isinstance(error_dict['timestamp'], datetime):
                    error_dict['timestamp'] = error_dict['timestamp'].isoformat()
                await ws.send_json(error_dict)
                logger.info(f"Sent error to scan task {task_id}: {error.error}")
            except Exception as e:
                logger.error(f"Error sending error message: {e}")

    async def send_cancelled(self, task_id: str, cancelled: ScanCancelled):
        """Send cancellation message."""
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]

        for ws in task.websockets:
            try:
                cancelled_dict = cancelled.dict()
                if 'timestamp' in cancelled_dict and isinstance(cancelled_dict['timestamp'], datetime):
                    cancelled_dict['timestamp'] = cancelled_dict['timestamp'].isoformat()
                await ws.send_json(cancelled_dict)
                logger.info(f"Sent cancellation to scan task {task_id}")
            except Exception as e:
                logger.error(f"Error sending cancellation: {e}")

    def cancel_task(self, task_id: str):
        """Cancel a task."""
        if task_id in self.tasks:
            self.tasks[task_id].cancelled = True
            logger.info(f"Scan task {task_id} cancelled")

    def is_cancelled(self, task_id: str) -> bool:
        """Check if task is cancelled."""
        if task_id not in self.tasks:
            return False
        return self.tasks[task_id].cancelled

    async def cleanup_task(self, task_id: str):
        """Clean up a specific task."""
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]
        user_id = task.user_id

        async with self._lock:
            # Remove from tasks
            if task_id in self.tasks:
                del self.tasks[task_id]

            # Remove from user tasks
            if user_id in self._user_tasks:
                self._user_tasks[user_id].discard(task_id)
                if not self._user_tasks[user_id]:
                    del self._user_tasks[user_id]

            logger.info(f"Cleaned up scan task {task_id}")

    async def cleanup_expired_tasks(self, ttl_hours: int = 2):
        """Clean up expired tasks."""
        async with self._lock:
            expired = [
                task_id for task_id, task in self.tasks.items()
                if task.is_expired(ttl_hours) and not task.websockets
            ]

            for task_id in expired:
                task = self.tasks[task_id]
                user_id = task.user_id

                # Remove from tasks
                del self.tasks[task_id]

                # Remove from user tasks
                if user_id in self._user_tasks:
                    self._user_tasks[user_id].discard(task_id)
                    if not self._user_tasks[user_id]:
                        del self._user_tasks[user_id]

                logger.info(f"Cleaned up expired scan task {task_id}")


# Global instance
scan_manager = ScanManager()


# Background task for cleanup
async def cleanup_scan_task_background():
    """Background task to clean up expired scan tasks."""
    while True:
        await asyncio.sleep(3600)  # Every hour
        await scan_manager.cleanup_expired_tasks()
