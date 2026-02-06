"""Transcription models."""
from enum import Enum
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class TranscriptionStage(str, Enum):
    """Этапы транскрибации."""
    STAGE_0_VIDEO_EXTRACT = "stage_0_video_extract"
    STAGE_NORMALIZE = "stage_normalize"
    STAGE_1_SPLITTING = "stage_1_splitting"
    STAGE_2_TRANSCRIBING = "stage_2_transcribing"
    STAGE_3_MERGING = "stage_3_merging"
    COMPLETED = "completed"
    FAILED = "failed"


class ProgressUpdate(BaseModel):
    """Обновление прогресса для WebSocket."""
    type: str = "progress"
    task_id: str
    stage: TranscriptionStage
    stage_number: int = Field(..., ge=0, le=4)
    stage_name: str
    progress_percent: int = Field(..., ge=0, le=100)
    current_chunk: Optional[int] = None
    total_chunks: Optional[int] = None
    message: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TranscriptionResult(BaseModel):
    """Результат транскрибации."""
    type: str = "completed"
    task_id: str
    result: dict
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TranscriptionError(BaseModel):
    """Ошибка транскрибации."""
    type: str = "error"
    task_id: str
    stage: TranscriptionStage
    progress_percent: int
    error: str
    error_code: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
