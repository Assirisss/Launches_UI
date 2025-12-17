"""Expert data models."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ExpertCreate(BaseModel):
    """Model for creating a new expert."""
    
    name: str = Field(..., min_length=1, max_length=255, description="Expert name")
    description: Optional[str] = Field(None, max_length=2000, description="Expert description")


class ExpertUpdate(BaseModel):
    """Model for updating an expert."""
    
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Expert name")
    description: Optional[str] = Field(None, max_length=2000, description="Expert description")


class ExpertResponse(BaseModel):
    """Model for expert response."""
    
    id: str = Field(..., description="Expert unique identifier")
    name: str = Field(..., description="Expert name")
    description: Optional[str] = Field(None, description="Expert description")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True
