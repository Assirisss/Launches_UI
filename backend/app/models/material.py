"""Material data models."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class MaterialCreate(BaseModel):
    """Model for creating a new material."""
    
    name: Optional[str] = Field(None, max_length=255, description="Material name (optional, uses filename if not provided)")


class MaterialResponse(BaseModel):
    """Model for material response."""
    
    id: str = Field(..., description="Material unique identifier")
    name: str = Field(..., description="Material name")
    filename: str = Field(..., description="Original filename")
    file_path: str = Field(..., description="Path to stored file")
    file_size: int = Field(..., description="File size in bytes")
    mime_type: Optional[str] = Field(None, description="File MIME type")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True

