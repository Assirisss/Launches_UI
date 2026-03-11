"""Expert data models."""
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class Priority(str, Enum):
    """Expert priority levels."""
    
    LOW = "Низкий"
    MEDIUM = "Средний"
    HIGH = "Высокий"


class ExpertCreate(BaseModel):
    """Model for creating a new expert."""
    
    name: str = Field(..., min_length=1, max_length=255, description="Expert name")
    description: Optional[str] = Field(None, max_length=2000, description="Expert description")
    telegram: Optional[str] = Field(None, max_length=255, description="Telegram username or link")
    youtube: Optional[str] = Field(None, max_length=500, description="YouTube channel URL")
    niche: Optional[str] = Field(None, max_length=255, description="Expert niche")
    priority: Optional[Priority] = Field(None, description="Expert priority: Низкий, Средний, Высокий")


class ExpertUpdate(BaseModel):
    """Model for updating an expert."""
    
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Expert name")
    description: Optional[str] = Field(None, max_length=2000, description="Expert description")
    telegram: Optional[str] = Field(None, max_length=255, description="Telegram username or link")
    youtube: Optional[str] = Field(None, max_length=500, description="YouTube channel URL")
    niche: Optional[str] = Field(None, max_length=255, description="Expert niche")
    priority: Optional[Priority] = Field(None, description="Expert priority: Низкий, Средний, Высокий")


class ExpertResponse(BaseModel):
    """Model for expert response."""

    id: str = Field(..., description="Expert unique identifier")
    name: str = Field(..., description="Expert name")
    description: Optional[str] = Field(None, description="Expert description")
    telegram: Optional[str] = Field(None, description="Telegram username or link")
    youtube: Optional[str] = Field(None, description="YouTube channel URL")
    niche: Optional[str] = Field(None, description="Expert niche")
    priority: Optional[Priority] = Field(None, description="Expert priority: Низкий, Средний, Высокий")
    folder_id: Optional[str] = Field(None, description="Folder ID for organization")
    telegram_posts: Optional[str] = Field(None, description="Parsed Telegram posts in JSON format")
    # Analysis fields
    analysis_profile: Optional[str] = Field(None, description="Expert profile analysis")
    analysis_products: Optional[str] = Field(None, description="Expert products analysis")
    analysis_strengths: Optional[str] = Field(None, description="Expert strengths analysis")
    analysis_style: Optional[str] = Field(None, description="Expert style analysis")
    analysis_context: Optional[str] = Field(None, description="Expert context analysis")
    analyzed_at: Optional[datetime] = Field(None, description="Last analysis timestamp")
    # Offer fields
    last_offer_text: Optional[str] = Field(None, description="Last generated offer text")
    last_offer_topic: Optional[str] = Field(None, description="Last offer topic")
    last_offer_created_at: Optional[datetime] = Field(None, description="Last offer creation timestamp")
    # System fields
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        from_attributes = True


class ExpertSummaryResponse(BaseModel):
    """Lightweight model for expert list (excludes heavy fields like telegram_posts, analysis_*, last_offer_*)."""

    id: str = Field(..., description="Expert unique identifier")
    name: str = Field(..., description="Expert name")
    description: Optional[str] = Field(None, description="Expert description")
    telegram: Optional[str] = Field(None, description="Telegram username or link")
    youtube: Optional[str] = Field(None, description="YouTube channel URL")
    niche: Optional[str] = Field(None, description="Expert niche")
    priority: Optional[str] = Field(None, description="Expert priority")
    folder_id: Optional[str] = Field(None, description="Folder ID for organization")
    analyzed_at: Optional[datetime] = Field(None, description="Last analysis timestamp")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        from_attributes = True


class OfferSaveRequest(BaseModel):
    """Model for saving manual offer."""

    offer_text: str = Field(..., min_length=1, description="Offer text")
    topic: str = Field(..., min_length=1, max_length=500, description="Offer topic")
