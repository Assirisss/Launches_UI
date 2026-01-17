"""Extract models - data models for extract tasks."""
from pydantic import BaseModel
from typing import Optional
from enum import Enum


class ExtractStage(str, Enum):
    """Этапы обработки выжимки."""
    READING_FILE = "reading_file"  # Чтение файла
    PROCESSING = "processing"  # Обработка через LLM
    COMPLETED = "completed"  # Завершено
    FAILED = "failed"  # Ошибка


class ProgressUpdate(BaseModel):
    """Обновление прогресса."""
    task_id: str
    stage: ExtractStage
    progress_percent: int
    message: Optional[str] = None


class ExtractResult(BaseModel):
    """Результат обработки."""
    task_id: str
    stage: ExtractStage
    progress_percent: int
    result: str
    original_filename: str
    extract_type: str
    success: bool


class ExtractError(BaseModel):
    """Ошибка обработки."""
    task_id: str
    stage: ExtractStage
    progress_percent: int
    error: str
    error_code: str
