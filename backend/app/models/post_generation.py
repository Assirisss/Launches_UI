"""Post generation WebSocket models."""
from enum import Enum
from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime


class PostGenerationStage(str, Enum):
    """Post generation stages for progress tracking."""
    STAGE_QDRANT_SEARCH = "stage_qdrant_search"
    STAGE_LIGHTRAG_QUERY = "stage_lightrag_query"
    STAGE_CONTEXT_ASSEMBLY = "stage_context_assembly"
    STAGE_LLM_GENERATION = "stage_llm_generation"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


STAGE_NAMES = {
    PostGenerationStage.STAGE_QDRANT_SEARCH: "Поиск в библиотеке книг",
    PostGenerationStage.STAGE_LIGHTRAG_QUERY: "Запрос к графу знаний",
    PostGenerationStage.STAGE_CONTEXT_ASSEMBLY: "Составление контекста",
    PostGenerationStage.STAGE_LLM_GENERATION: "Генерация поста",
    PostGenerationStage.COMPLETED: "Готово",
    PostGenerationStage.FAILED: "Ошибка",
    PostGenerationStage.CANCELLED: "Отменено",
}


class PostProgressUpdate(BaseModel):
    """WebSocket: progress update."""
    type: str = "progress"
    task_id: str
    stage: str
    stage_name: str
    progress_percent: int = 0
    message: str = ""
    log_entry: Optional[Dict[str, str]] = None


class PostCompleted(BaseModel):
    """WebSocket: generation completed."""
    type: str = "completed"
    task_id: str
    result: Dict  # {post: str, logs: list}


class PostError(BaseModel):
    """WebSocket: error message."""
    type: str = "error"
    task_id: str
    error: str
    logs: List[Dict[str, str]] = Field(default_factory=list)


class PostCancelled(BaseModel):
    """WebSocket: cancellation message."""
    type: str = "cancelled"
    task_id: str


class StartPostGenerationRequest(BaseModel):
    """Request to start post generation via WebSocket."""
    topic: str = Field(..., min_length=3, description="Post topic")
    meaning: Optional[str] = Field(None, description="Meaning/purpose")
    model: Optional[str] = Field("gpt-5", description="Model key")
    api_model: Optional[str] = Field(None, description="API model name")
    system_prompt: Optional[str] = Field(None, description="Custom system prompt")
    prompt_template: Optional[str] = Field(None, description="Custom prompt template")
    use_books_library: Optional[bool] = Field(True, description="Use books library")
    use_knowledge_graph: Optional[bool] = Field(True, description="Use knowledge graph")
    brand_voice_id: Optional[str] = Field(None, description="Brand Voice ID")


class StartPostRegenerationRequest(BaseModel):
    """Request to start post regeneration via WebSocket."""
    post: str = Field(..., min_length=1, description="Current post text")
    feedback: str = Field(..., min_length=1, description="Feedback")
    model: Optional[str] = Field("gpt-5", description="Model key")
    api_model: Optional[str] = Field(None, description="API model name")
    system_prompt: Optional[str] = Field(None, description="Custom system prompt (fallback)")
    regenerate_prompt: Optional[str] = Field(None, description="Custom regeneration prompt")
    regenerate_template: Optional[str] = Field(None, description="Custom regeneration template")
    brand_voice_id: Optional[str] = Field(None, description="Brand Voice ID")


class StartTaskResponse(BaseModel):
    """Response when starting a generation task."""
    task_id: str
    websocket_url: str


class TaskStatusResponse(BaseModel):
    """Response for task status check."""
    task_id: str
    status: str  # pending, processing, completed, failed, cancelled
    stage: Optional[str] = None
    stage_name: Optional[str] = None
    progress_percent: int = 0
    result: Optional[Dict] = None  # {post, logs} if completed
    logs: List[Dict[str, str]] = Field(default_factory=list)
