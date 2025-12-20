"""Content plan data models."""
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, Field


class ContentPlanPostCreate(BaseModel):
    """Model for creating a new content plan post."""
    
    title: str = Field(..., min_length=1, max_length=255, description="Post title")
    text: str = Field(..., min_length=1, description="Post text content")
    publish_date: date = Field(..., description="Post publication date")
    parent_post_id: Optional[str] = Field(None, description="ID of parent post this post continues")
    # expert_id is taken from URL path parameter, not from request body


class ContentPlanPostUpdate(BaseModel):
    """Model for updating a content plan post."""
    
    title: Optional[str] = Field(None, min_length=1, max_length=255, description="Post title")
    text: Optional[str] = Field(None, min_length=1, description="Post text content")
    publish_date: Optional[date] = Field(None, description="Post publication date")
    parent_post_id: Optional[str] = Field(None, description="ID of parent post this post continues")


class ContentPlanPostResponse(BaseModel):
    """Model for content plan post response."""
    
    id: str = Field(..., description="Post unique identifier")
    title: str = Field(..., description="Post title")
    text: str = Field(..., description="Post text content")
    publish_date: date = Field(..., description="Post publication date")
    expert_id: str = Field(..., description="Expert ID this post belongs to")
    parent_post_id: Optional[str] = Field(None, description="ID of parent post this post continues")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True


