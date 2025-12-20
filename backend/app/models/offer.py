"""Offer data models."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class OfferCreate(BaseModel):
    """Model for creating a new offer."""
    
    title: str = Field(..., min_length=1, max_length=255, description="Offer title")
    content: str = Field(..., min_length=1, max_length=10000, description="Offer content")


class OfferUpdate(BaseModel):
    """Model for updating an offer."""
    
    title: Optional[str] = Field(None, min_length=1, max_length=255, description="Offer title")
    content: Optional[str] = Field(None, min_length=1, max_length=10000, description="Offer content")


class OfferResponse(BaseModel):
    """Model for offer response."""
    
    id: str = Field(..., description="Offer unique identifier")
    title: str = Field(..., description="Offer title")
    content: str = Field(..., description="Offer content")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True


