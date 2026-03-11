"""Telegram authentication router for per-user session management."""
import asyncio
import logging
import re
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Request, status
from pydantic import BaseModel, Field, field_validator

from backend.app.core.dependencies import get_current_user
from backend.app.services.telegram_parser import (
    get_telegram_client,
    remove_telegram_client,
    SessionPasswordNeededError,
    TELETHON_AVAILABLE,
)
from backend.app.services.rate_limit_service import (
    check_rate_limit, record_failed_attempt, clear_rate_limit,
)

router = APIRouter(prefix="/telegram", tags=["Telegram Auth"])
logger = logging.getLogger(__name__)


def _mask_phone(phone: str) -> str:
    """Mask phone number for logging, showing only last 4 digits."""
    if len(phone) <= 4:
        return "****"
    return "*" * (len(phone) - 4) + phone[-4:]


class TelegramAuthRequest(BaseModel):
    """Request model for Telegram authentication."""
    phone: str = Field(..., description="Phone number with country code (e.g., +79991234567)")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        # Strip spaces, dashes, parentheses
        v = re.sub(r"[\s\-\(\)]", "", v)
        # 89991234567 → +79991234567
        if v.startswith("8") and len(v) == 11:
            v = "+7" + v[1:]
        # 79991234567 → +79991234567
        if not v.startswith("+"):
            v = "+" + v
        if not re.match(r"^\+\d{10,15}$", v):
            raise ValueError("Phone must be in format +XXXXXXXXXXX (10-15 digits after +)")
        return v


class TelegramCodeRequest(BaseModel):
    """Request model for Telegram code verification."""
    phone: str = Field(..., description="Phone number with country code")
    code: str = Field(..., description="Verification code from Telegram")
    password: Optional[str] = Field(None, description="2FA password if required", max_length=128)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        # Strip spaces, dashes, parentheses
        v = re.sub(r"[\s\-\(\)]", "", v)
        # 89991234567 → +79991234567
        if v.startswith("8") and len(v) == 11:
            v = "+7" + v[1:]
        # 79991234567 → +79991234567
        if not v.startswith("+"):
            v = "+" + v
        if not re.match(r"^\+\d{10,15}$", v):
            raise ValueError("Phone must be in format +XXXXXXXXXXX (10-15 digits after +)")
        return v

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        if not re.match(r"^\d{4,6}$", v):
            raise ValueError("Code must be 4-6 digits")
        return v


class TelegramAuthStatusResponse(BaseModel):
    """Response model for Telegram auth status."""
    authorized: bool = Field(..., description="Whether user is authorized")
    username: Optional[str] = Field(None, description="Telegram username")
    first_name: Optional[str] = Field(None, description="Telegram first name")
    last_name: Optional[str] = Field(None, description="Telegram last name")


@router.get("/auth/status", response_model=TelegramAuthStatusResponse)
async def get_auth_status(current_user: dict = Depends(get_current_user)):
    """
    Check if current user is authorized in Telegram.

    Returns:
        Authorization status and user info if authorized
    """
    if not TELETHON_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram functionality is not available. Telethon library is not installed."
        )

    try:
        user_id = current_user["id"]
        client = await get_telegram_client(user_id)

        # Connect if not connected
        if not client.is_connected():
            await asyncio.wait_for(client.connect(), timeout=10.0)

        # Check authorization
        is_authorized = await client.is_user_authorized()

        if is_authorized:
            # Get user info
            try:
                me = await client.get_me()
                if me is None:
                    logger.warning(f"Stale Telegram session for user {user_id}, cleaning up")
                    await remove_telegram_client(user_id)
                    return TelegramAuthStatusResponse(authorized=False)
                return TelegramAuthStatusResponse(
                    authorized=True,
                    username=me.username,
                    first_name=me.first_name,
                    last_name=me.last_name
                )
            except Exception as e:
                # If we can't get user info, consider as not authorized
                logger.warning(f"Could not get Telegram user info: {e}")
                return TelegramAuthStatusResponse(authorized=False)
        else:
            return TelegramAuthStatusResponse(authorized=False)

    except Exception as e:
        # Any error during auth check means user is not authorized
        # This can happen when session file doesn't exist, is corrupted, or connection fails
        logger.info(f"Telegram auth check failed for user {current_user['id']}: {e}")
        return TelegramAuthStatusResponse(authorized=False)


@router.post("/auth/send-code")
async def send_auth_code(
    request: TelegramAuthRequest,
    http_request: Request,
    current_user: dict = Depends(get_current_user)
):
    """
    Send authentication code to user's phone via Telegram.

    Args:
        request: Phone number to send code to

    Returns:
        Success message
    """
    if not TELETHON_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram functionality is not available. Telethon library is not installed."
        )

    user_id = current_user["id"]
    ip_address = http_request.client.host if http_request.client else "unknown"

    # Rate limiting
    is_blocked, blocked_until = await check_rate_limit(f"tg_send_code:{user_id}", ip_address)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later."
        )

    try:
        client = await get_telegram_client(user_id)

        # Connect if not connected
        if not client.is_connected():
            await asyncio.wait_for(client.connect(), timeout=10.0)

        # Check if already authorized
        if await client.is_user_authorized():
            me = await client.get_me()
            if me is None:
                # Stale session — clean up and proceed to send code
                logger.warning(f"Stale Telegram session for user {user_id}, cleaning up")
                await remove_telegram_client(user_id)
                client = await get_telegram_client(user_id)
                if not client.is_connected():
                    await asyncio.wait_for(client.connect(), timeout=10.0)
            else:
                return {
                    "message": "Already authorized",
                    "username": me.username,
                    "first_name": me.first_name
                }

        # Send code request
        await client.send_code_request(request.phone)
        logger.info(f"Sent Telegram auth code to {_mask_phone(request.phone)} for user {user_id}")

        return {
            "message": "Verification code sent to Telegram",
            "phone": request.phone
        }

    except Exception as e:
        logger.error(f"Error sending Telegram auth code for user {user_id}: {e}", exc_info=True)
        await record_failed_attempt(f"tg_send_code:{user_id}", ip_address)
        await remove_telegram_client(user_id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to send verification code. Please check the phone number and try again."
        )


@router.post("/auth/verify-code")
async def verify_auth_code(
    request: TelegramCodeRequest,
    http_request: Request,
    current_user: dict = Depends(get_current_user)
):
    """
    Verify authentication code and complete Telegram authorization.

    Args:
        request: Phone number, verification code, and optional 2FA password

    Returns:
        Success message with user info
    """
    if not TELETHON_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram functionality is not available. Telethon library is not installed."
        )

    user_id = current_user["id"]
    ip_address = http_request.client.host if http_request.client else "unknown"

    # Rate limiting
    is_blocked, blocked_until = await check_rate_limit(f"tg_verify:{user_id}", ip_address)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later."
        )

    try:
        client = await get_telegram_client(user_id)

        # Connect if not connected
        if not client.is_connected():
            await asyncio.wait_for(client.connect(), timeout=10.0)

        # Try to sign in with code
        try:
            await client.sign_in(request.phone, request.code)
            logger.info(f"Successfully authorized Telegram for user {user_id}")
        except SessionPasswordNeededError:
            if request.password:
                # Try with password
                await client.sign_in(password=request.password)
                logger.info(f"Successfully authorized Telegram with 2FA for user {user_id}")
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="2FA password required. Please provide password field."
                )
        except Exception as e:
            raise

        # Get user info
        me = await client.get_me()
        if me is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Authorization succeeded but could not get user info. Please try again."
            )

        # Clear rate limit on success
        await clear_rate_limit(f"tg_verify:{user_id}", ip_address)

        return {
            "message": "Successfully authorized",
            "username": me.username,
            "first_name": me.first_name,
            "last_name": me.last_name
        }

    except HTTPException:
        raise
    except Exception as e:
        # Do NOT use exc_info=True here — traceback may contain 2FA password from call frames
        logger.error(f"Error verifying Telegram auth code for user {user_id}: {type(e).__name__}: {e}")
        await record_failed_attempt(f"tg_verify:{user_id}", ip_address)
        await remove_telegram_client(user_id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to verify code. Please check the code and try again."
        )


@router.post("/auth/logout")
async def logout_telegram(current_user: dict = Depends(get_current_user)):
    """
    Logout from Telegram and remove session.

    Returns:
        Success message
    """
    if not TELETHON_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram functionality is not available. Telethon library is not installed."
        )

    try:
        user_id = current_user["id"]
        client = await get_telegram_client(user_id)

        # Connect if not connected
        if not client.is_connected():
            await client.connect()

        # Check if already logged out
        is_authorized = await client.is_user_authorized()
        if not is_authorized:
            logger.info(f"User {user_id} already logged out from Telegram")
            await remove_telegram_client(user_id)
            return {
                "message": "Already logged out from Telegram"
            }

        # Log out
        await client.log_out()
        logger.info(f"Logged out from Telegram for user {user_id}")

        # Clean up client cache and session file
        await remove_telegram_client(user_id)

        return {
            "message": "Successfully logged out from Telegram"
        }

    except Exception as e:
        # If logout fails, it might be because user is already logged out
        # or session doesn't exist - that's fine, clean up and return success
        logger.info(f"Logout attempt for user {current_user['id']}: {e}")
        await remove_telegram_client(current_user["id"])
        return {
            "message": "Logged out from Telegram (session may have been invalid)"
        }
