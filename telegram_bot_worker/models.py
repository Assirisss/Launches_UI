"""Pydantic models for Telegram Bot Worker."""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class QuestionOption(BaseModel):
    """Question option model."""
    id: str
    text: str
    order: int


class Question(BaseModel):
    """Question model."""
    id: str
    question_text: str
    order: int
    options: List[QuestionOption] = Field(default_factory=list)


class BotConfig(BaseModel):
    """Bot configuration model."""
    bot_id: str
    token: str
    questions: List[Question] = Field(default_factory=list)
    admin_user_id: str


class CompletionMediaData(BaseModel):
    """Медиа для финального сообщения."""
    filename: str
    content_base64: str  # base64-encoded file content
    mime_type: str
    media_type: str  # 'photo', 'video', 'document'


class AddBotRequest(BaseModel):
    """Request to add a bot."""
    bot_id: str
    encrypted_token: str  # Fernet-encrypted bot token — decrypted by Worker before use
    questions: List[Dict[str, Any]] = Field(default_factory=list)
    admin_user_id: str

    # Customizable messages
    welcome_message: str = "Добро пожаловать! 👋"
    completion_message: str = "Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены."
    completion_media: Optional[CompletionMediaData] = None
    already_completed_message: str = "Вы уже прошли опрос. Спасибо за участие! ✅"


class BotStatusResponse(BaseModel):
    """Bot status response."""
    bot_id: str
    active: bool
    polling: bool = True
    questions_count: int


class WorkerHealthResponse(BaseModel):
    """Worker health check response."""
    status: str  # "healthy", "degraded", or "unhealthy"
    active_bots: int
    polling_bots: int
    polling: bool  # True if any bot is polling
    polling_healthy: bool = True  # Polling is active and not in recovery
    polling_failed_at: Optional[str] = None  # ISO timestamp of polling failure
    db_connected: bool = True  # Database connection status
    error: Optional[str] = None  # Error message if unhealthy


class WorkerBotsResponse(BaseModel):
    """List of active bots response."""
    bots: List[BotStatusResponse]
    count: int
