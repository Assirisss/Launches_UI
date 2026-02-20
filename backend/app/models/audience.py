"""Audience analysis data models."""
from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field


class SubscriberCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    contact: Optional[str] = None
    notes: Optional[str] = None


class SubscriberUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    contact: Optional[str] = None
    notes: Optional[str] = None


class SubscriberResponse(BaseModel):
    id: str
    user_id: str
    name: str
    contact: Optional[str] = None
    notes: Optional[str] = None
    has_answers: bool = False
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class QuestionItem(BaseModel):
    id: str
    text: str
    type: str = "text"


class TemplateUpsert(BaseModel):
    title: str = Field(default="Анкета подписчика", max_length=500)
    questions: List[QuestionItem]


class TemplateResponse(BaseModel):
    id: str
    user_id: str
    title: str
    questions: List[QuestionItem]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AnswersUpsert(BaseModel):
    answers: Dict[str, str] = Field(default_factory=dict)
    call_notes: Optional[str] = None


class AnswersResponse(BaseModel):
    id: str
    subscriber_id: str
    answers: Dict[str, str]
    call_notes: Optional[str] = None
    filled_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AudienceReport(BaseModel):
    report: str
    subscribers_analyzed: int
