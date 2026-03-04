"""User data models."""
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, EmailStr, field_validator


class UserRole(str, Enum):
    """User role levels."""
    USER = "user"
    ADMIN = "admin"
    PRO = "pro"
    SUPER_ADMIN = "super_admin"


class UserCreate(BaseModel):
    """Model for user registration."""
    username: str = Field(..., min_length=3, max_length=100, description="Username for login")
    email: EmailStr = Field(..., description="User email")
    password: str = Field(..., min_length=6, description="User password")
    accepted_terms: bool = Field(..., description="User accepted offer agreement and privacy policy")

    @field_validator('accepted_terms')
    @classmethod
    def terms_must_be_accepted(cls, v):
        if not v:
            raise ValueError('You must accept the offer agreement and privacy policy')
        return v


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
    is_verified: bool = Field(..., description="Is email verified")
    group_id: Optional[str] = Field(None, description="Group ID the user belongs to")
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


class EmailVerificationCode(BaseModel):
    """Model for email verification code."""
    user_id: str = Field(..., description="User ID")
    code: str = Field(..., min_length=6, max_length=6, description="6-digit verification code")


class EmailVerificationStatus(BaseModel):
    """Model for email verification status response."""
    is_verified: bool = Field(..., description="Whether email is verified")
    attempts_left: Optional[int] = Field(None, description="Number of attempts left")
    expires_at: Optional[datetime] = Field(None, description="Code expiration time")
    can_resend: bool = Field(..., description="Whether code can be resent")
    blocked_until: Optional[datetime] = Field(None, description="Block expiration time")


class RegistrationResponse(BaseModel):
    """Model for registration response (without token, requires verification)."""
    user_id: str = Field(..., description="User ID for verification")
    email: str = Field(..., description="Email where verification code was sent")
    message: str = Field(..., description="Success message")


class AssignAdminRequest(BaseModel):
    """Model for assigning admin role to user."""
    email: EmailStr = Field(..., description="Email of user to promote to admin")


class AssignAdminResponse(BaseModel):
    """Model for assign admin response."""
    message: str
    user: UserResponse


class AssignProRequest(BaseModel):
    """Model for assigning pro role to user."""
    email: EmailStr = Field(..., description="Email of user to promote to pro")


class AssignProResponse(BaseModel):
    """Model for assign pro response."""
    message: str
    user: UserResponse


class ChangeRoleRequest(BaseModel):
    """Model for changing user role."""
    email: EmailStr = Field(..., description="Email of user whose role to change")
    role: UserRole = Field(..., description="New role to assign")


class ChangeRoleResponse(BaseModel):
    """Model for change role response."""
    message: str
    user: UserResponse


class ChangePasswordRequest(BaseModel):
    """Model for password change request."""
    old_password: str = Field(..., min_length=6, description="Current password")
    new_password: str = Field(..., min_length=6, description="New password")


class ChangePasswordResponse(BaseModel):
    """Model for password change response."""
    message: str = Field(..., description="Success message")


class ForgotPasswordRequest(BaseModel):
    """Model for forgot password request."""
    email: EmailStr = Field(..., description="Email address to send reset code")


class ForgotPasswordResponse(BaseModel):
    """Model for forgot password response."""
    user_id: str = Field(..., description="User ID for verification")
    email: str = Field(..., description="Email where reset code was sent")
    message: str = Field(..., description="Success message")


class VerifyResetCodeRequest(BaseModel):
    """Model for verifying password reset code."""
    user_id: str = Field(..., description="User ID")
    code: str = Field(..., min_length=6, max_length=6, description="6-digit reset code")


class ResetPasswordRequest(BaseModel):
    """Model for resetting password with code."""
    user_id: str = Field(..., description="User ID")
    code: str = Field(..., min_length=6, max_length=6, description="6-digit reset code")
    new_password: str = Field(..., min_length=6, description="New password")


class ResetPasswordResponse(BaseModel):
    """Model for reset password response."""
    message: str = Field(..., description="Success message")
