"""Usage tracking and rate limiting router."""
import logging
from fastapi import APIRouter, Depends, HTTPException

from backend.app.core.dependencies import get_current_user, require_super_admin
from backend.app.services.usage_service import (
    get_usage_stats,
    get_all_users_usage,
    set_user_limits,
    reset_user_limits,
)
from backend.app.models.usage import SetLimitsRequest

router = APIRouter(prefix="/usage", tags=["Usage"])
logger = logging.getLogger(__name__)


@router.get("/stats")
async def get_my_usage(current_user: dict = Depends(get_current_user)):
    """Get current user's usage statistics."""
    stats = await get_usage_stats(current_user["id"])
    return stats


@router.get("/admin/users")
async def get_admin_users_usage(current_user: dict = Depends(require_super_admin)):
    """Get all users' usage statistics (super_admin only)."""
    return await get_all_users_usage()


@router.post("/admin/limits")
async def set_admin_limits(
    request: SetLimitsRequest,
    current_user: dict = Depends(require_super_admin)
):
    """Set per-user limits (super_admin only)."""
    if request.usage_type not in ("llm", "transcription"):
        raise HTTPException(status_code=400, detail="Invalid usage_type")
    await set_user_limits(
        user_id=request.user_id,
        usage_type=request.usage_type,
        daily_limit=request.daily_limit,
        monthly_limit=request.monthly_limit,
        updated_by=current_user["id"],
    )
    return {"message": "Limits updated"}


@router.delete("/admin/limits/{user_id}/{usage_type}")
async def reset_admin_limits(
    user_id: str,
    usage_type: str,
    current_user: dict = Depends(require_super_admin)
):
    """Reset per-user limits to defaults (super_admin only)."""
    if usage_type not in ("llm", "transcription"):
        raise HTTPException(status_code=400, detail="Invalid usage_type")
    await reset_user_limits(user_id, usage_type)
    return {"message": "Limits reset to defaults"}
