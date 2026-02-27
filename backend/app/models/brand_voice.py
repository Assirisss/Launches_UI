"""Pydantic models for Brand Voice (Style of Voice)."""

from typing import Optional
from pydantic import BaseModel


class BrandVoiceAnalyzeRequest(BaseModel):
    posts: str  # raw text of posts
    name: Optional[str] = None


class BrandVoiceUpdateRequest(BaseModel):
    name: Optional[str] = None
    brand_dna: Optional[dict] = None


class BrandVoiceResponse(BaseModel):
    id: str
    name: str
    source_posts: str
    brand_dna: Optional[dict] = None
    created_at: str
    updated_at: str
