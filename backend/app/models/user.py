"""User data models."""
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, EmailStr, field_validator


class UserRole(str, Enum):
    """User role levels."""
    USER = "user"
    ADMIN = "admin"


class UserCreate(BaseModel):
    """Model for user registration."""
    username: str = Field(..., min_length=3, max_length=100, description="Username for login")
    email: EmailStr = Field(..., description="User email")
    password: str = Field(..., min_length=6, description="User password")


class UserLogin(BaseModel):
    """Model for user login."""
    email: EmailStr = Field(..., description="Email address")
    password: str = Field(..., description="Password")


class UserUpdate(BaseModel):
    """Model for updating user profile."""
    email: Optional[EmailStr] = Field(None, description="User email")
    password: Optional[str] = Field(None, min_length=6, description="New password")


class UserResponse(BaseModel):
    """Model for user response (without password)."""
    id: str = Field(..., description="User unique identifier")
    username: str = Field(..., description="Username")
    email: str = Field(..., description="User email")
    role: UserRole = Field(..., description="User role: user or admin")
    is_active: bool = Field(..., description="Is user active")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        from_attributes = True


class Token(BaseModel):
    """Model for JWT token response."""
    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(default="bearer", description="Token type")
    user: UserResponse = Field(..., description="User information")


class TokenData(BaseModel):
    """Model for JWT token payload data."""
    user_id: str = Field(..., description="User ID from token")
    username: str = Field(..., description="Username from token")
    role: UserRole = Field(..., description="User role from token")
