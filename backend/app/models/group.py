"""Group data models."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class GroupCreate(BaseModel):
    """Model for creating a group."""
    name: str = Field(..., min_length=1, max_length=255, description="Group name")


class GroupResponse(BaseModel):
    """Model for group response."""
    id: str
    name: str
    owner_id: str
    invite_code: str
    member_count: Optional[int] = 0
    created_at: datetime
    updated_at: datetime


class GroupMember(BaseModel):
    """Model for group member info."""
    id: str
    username: str
    email: str
    role: str
    is_active: bool
    joined_at: Optional[datetime] = None


class JoinGroupRequest(BaseModel):
    """Model for joining a group by invite code."""
    invite_code: str = Field(..., min_length=1, max_length=64, description="Invite code")


class JoinGroupResponse(BaseModel):
    """Model for join group response."""
    message: str
    group: GroupResponse


class LeaveGroupResponse(BaseModel):
    """Model for leave group response."""
    message: str


class RegenerateInviteCodeResponse(BaseModel):
    """Model for regenerate invite code response."""
    message: str
    invite_code: str
