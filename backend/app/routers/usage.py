"""Usage tracking and rate limiting router."""
import logging
from fastapi import APIRouter, Depends, HTTPException

from backend.app.core.dependencies import get_current_user, require_super_admin
from backend.app.services.usage_service import (
    get_usage_stats,
    get_all_users_usage,
    set_user_limits,
    set_bulk_limits,
    reset_user_limits,
)
from backend.app.models.usage import SetLimitsRequest, BulkLimitsRequest

VALID_USAGE_TYPES = ("llm", "transcription", "channel_search")

router = APIRouter(prefix="/usage", tags=["Usage"])
logger = logging.getLogger(__name__)


@router.get("/stats")
async def get_my_usage(current_user: dict = Depends(get_current_user)):
    """Get current user's usage statistics."""
    try:
        stats = await get_usage_stats(current_user["id"])
        return stats
    except Exception as e:
        logger.error(f"Error getting usage stats for user {current_user['id']}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get usage statistics")


@router.get("/admin/users")
async def get_admin_users_usage(current_user: dict = Depends(require_super_admin)):
    """Get all users' usage statistics (super_admin only)."""
    try:
        return await get_all_users_usage()
    except Exception as e:
        logger.error(f"Error getting all users usage: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get users usage statistics")


@router.post("/admin/limits")
async def set_admin_limits(
    request: SetLimitsRequest,
    current_user: dict = Depends(require_super_admin)
):
    """Set per-user limits (super_admin only)."""
    if request.usage_type not in VALID_USAGE_TYPES:
        raise HTTPException(status_code=400, detail="Invalid usage_type")
    try:
        await set_user_limits(
            user_id=request.user_id,
            usage_type=request.usage_type,
            daily_limit=request.daily_limit,
            monthly_limit=request.monthly_limit,
            updated_by=current_user["id"],
        )
        return {"message": "Limits updated"}
    except Exception as e:
        logger.error(f"Error setting limits for user {request.user_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to set user limits")


@router.post("/admin/bulk-limits")
async def set_admin_bulk_limits(
    request: BulkLimitsRequest,
    current_user: dict = Depends(require_super_admin)
):
    """Set limits for all users at once (super_admin only)."""
    if request.usage_type not in VALID_USAGE_TYPES:
        raise HTTPException(status_code=400, detail="Invalid usage_type")
    try:
        await set_bulk_limits(
            usage_type=request.usage_type,
            daily_limit=request.daily_limit,
            monthly_limit=request.monthly_limit,
            updated_by=current_user["id"],
        )
        return {"message": "Bulk limits updated"}
    except Exception as e:
        logger.error(f"Error setting bulk limits: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to set bulk limits")


@router.delete("/admin/limits/{user_id}/{usage_type}")
async def reset_admin_limits(
    user_id: str,
    usage_type: str,
    current_user: dict = Depends(require_super_admin)
):
    """Reset per-user limits to defaults (super_admin only)."""
    if usage_type not in VALID_USAGE_TYPES:
        raise HTTPException(status_code=400, detail="Invalid usage_type")
    try:
        await reset_user_limits(user_id, usage_type)
        return {"message": "Limits reset to defaults"}
    except Exception as e:
        logger.error(f"Error resetting limits for user {user_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to reset user limits")
