"""Pydantic models for Trends feature."""
from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel


class AddTopicRequest(BaseModel):
    keyword: str


class TopicResponse(BaseModel):
    id: str
    user_id: str
    keyword: str
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


class AddChannelRequest(BaseModel):
    channel: str  # @username or t.me link


class TrendChannelResponse(BaseModel):
    id: str
    user_id: str
    channel: str
    title: Optional[str] = None
    last_checked_at: Optional[datetime] = None
    last_message_id: int = 0
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


class TrendPostResponse(BaseModel):
    id: str
    user_id: str
    channel_id: str
    channel_username: str
    channel_title: Optional[str] = None
    telegram_message_id: int
    text: Optional[str] = None
    text_preview: Optional[str] = None
    date: Optional[datetime] = None
    views: int = 0
    reactions: List[Any] = []
    media_paths: List[str] = []
    media_urls: List[str] = []
    is_read: bool = False
    created_at: datetime


class TrendPostsListResponse(BaseModel):
    posts: List[TrendPostResponse]
    total: int


class MonitorStatusResponse(BaseModel):
    running: bool
    last_run: Optional[datetime] = None
    channels_count: int = 0
    posts_count: int = 0
