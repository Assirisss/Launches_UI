"""Authentication service."""
from datetime import timedelta
from typing import Optional
import logging

from backend.app.core.security import create_access_token, verify_token, ACCESS_TOKEN_EXPIRE_MINUTES
from backend.app.services.user_service import authenticate_user, get_user_by_id
from backend.app.models.user import UserRole, TokenData

logger = logging.getLogger(__name__)


async def login_user(email: str, password: str) -> Optional[dict]:
    """
    Login user and return access token.

    Args:
        email: User email address
        password: Password

    Returns:
        Dictionary with access_token, token_type and user info
    """
    user = await authenticate_user(email, password)
    if not user:
        return None

    # Create access token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "user_id": user["id"],
            "username": user["username"],
            "role": user["role"]
        },
        expires_delta=access_token_expires
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "role": user["role"],
            "is_active": user["is_active"],
            "is_verified": user["is_verified"],
            "group_id": user.get("group_id"),
            "created_at": user["created_at"],
            "updated_at": user["updated_at"]
        }
    }


async def get_current_user_from_token(token: str) -> Optional[dict]:
    """
    Get current user from JWT token.

    Args:
        token: JWT token string

    Returns:
        User dict or None if invalid
    """
    payload = verify_token(token)
    if not payload:
        logger.warning(f"get_current_user_from_token: Token verification failed")
        return None

    user_id = payload.get("user_id")
    if not user_id:
        logger.warning(f"get_current_user_from_token: No user_id in token payload")
        return None

    logger.debug(f"get_current_user_from_token: Looking up user_id={user_id}")
    user = await get_user_by_id(user_id)
    if user:
        logger.debug(f"get_current_user_from_token: Found user {user.get('username')}")
    else:
        logger.warning(f"get_current_user_from_token: User not found for id={user_id}")
    return user
