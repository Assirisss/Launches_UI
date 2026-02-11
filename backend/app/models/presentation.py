"""Pydantic models for presentations."""
from typing import Optional, List, Any
from datetime import datetime
from pydantic import BaseModel, Field


class PresentationCreate(BaseModel):
    title: str = Field(default="Без названия", max_length=255)
    slides_data: Optional[List[Any]] = None


class PresentationUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    slides_data: Optional[List[Any]] = None
    thumbnail: Optional[str] = None


class PresentationResponse(BaseModel):
    id: str
    user_id: str
    title: str
    slides_data: List[Any]
    thumbnail: Optional[str] = None
    is_shared: bool = False
    created_at: datetime
    updated_at: datetime


class PresentationListItem(BaseModel):
    id: str
    title: str
    thumbnail: Optional[str] = None
    is_shared: bool = False
    user_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ShareRequest(BaseModel):
    is_shared: bool


class TemplateCreate(BaseModel):
    title: str = Field(..., max_length=255)
    slides_data: List[Any]


class TemplateResponse(BaseModel):
    id: str
    title: str
    slides_data: List[Any]
    thumbnail: Optional[str] = None
    created_by: str
    created_at: datetime


class GenerateContentRequest(BaseModel):
    topic: str
    slide_context: Optional[str] = None


class GenerateContentResponse(BaseModel):
    content: str
