"""Funnel (CRM) data models."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class FunnelContactCreate(BaseModel):
    """Model for creating a new funnel contact."""
    name: str = Field(..., min_length=1, max_length=255)
    contact: Optional[str] = Field(None, max_length=255)
    telegram: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = Field(None, max_length=2000)


class FunnelContactUpdate(BaseModel):
    """Model for updating a funnel contact."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    contact: Optional[str] = Field(None, max_length=255)
    telegram: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = Field(None, max_length=2000)


class FunnelContactResponse(BaseModel):
    """Model for funnel contact response."""
    id: str
    name: str
    contact: Optional[str] = None
    telegram: Optional[str] = None
    stage: str
    purchase_amount: Optional[float] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class FunnelPromoteToPurchase(BaseModel):
    """Model for promoting a contact to purchased."""
    purchase_amount: float = Field(..., gt=0)


class FunnelStatsResponse(BaseModel):
    """Funnel statistics."""
    total_leads: int
    total_purchased: int
    conversion_rate: float
    total_revenue: float
    not_purchased_count: int
