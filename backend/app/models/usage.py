"""Pydantic models for usage tracking."""
from typing import Optional, Dict, Any
from pydantic import BaseModel


class UsageTypeStats(BaseModel):
    daily_used: int
    daily_limit: Optional[int] = None
    monthly_used: int
    monthly_limit: Optional[int] = None


class UserUsageResponse(BaseModel):
    llm: UsageTypeStats
    transcription: UsageTypeStats


class SetLimitsRequest(BaseModel):
    user_id: str
    usage_type: str
    daily_limit: Optional[int] = None
    monthly_limit: Optional[int] = None


class BulkLimitsRequest(BaseModel):
    usage_type: str
    daily_limit: Optional[int] = None
    monthly_limit: Optional[int] = None


class AdminUserUsage(BaseModel):
    id: str
    username: str
    email: str
    role: str
    usage: Dict[str, UsageTypeStats]
