"""User settings router."""
import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from backend.app.core.dependencies import get_current_user
from backend.app.services.user_settings_service import (
    get_user_setting,
    save_user_setting,
    get_all_user_settings,
    delete_user_setting
)

router = APIRouter(prefix="/settings", tags=["Settings"])

logger = logging.getLogger(__name__)


class SettingValue(BaseModel):
    """Setting value model."""
    value: Dict[str, Any]


@router.get("/{setting_key}")
async def get_setting(
    setting_key: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Get a specific user setting by key.

    Args:
        setting_key: Setting key (e.g., 'post_writer', 'objection_handler')

    Returns:
        Setting value or 404 if not found
    """
    try:
        user_id = current_user["id"]
        setting = await get_user_setting(user_id, setting_key)

        if setting is None:
            raise HTTPException(status_code=404, detail="Setting not found")

        return {"setting_key": setting_key, "value": setting}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting setting: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting setting: {str(e)}")


@router.post("/{setting_key}")
async def save_setting(
    setting_key: str,
    setting_data: SettingValue,
    current_user: dict = Depends(get_current_user)
):
    """
    Save or update a user setting.

    Args:
        setting_key: Setting key (e.g., 'post_writer', 'objection_handler')
        setting_data: Setting value

    Returns:
        Success message
    """
    try:
        user_id = current_user["id"]
        success = await save_user_setting(user_id, setting_key, setting_data.value)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to save setting")

        return {
            "message": "Setting saved successfully",
            "setting_key": setting_key
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving setting: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error saving setting: {str(e)}")


@router.get("")
async def get_all_settings(current_user: dict = Depends(get_current_user)):
    """
    Get all settings for the current user.

    Returns:
        Dict of all user settings
    """
    try:
        user_id = current_user["id"]
        settings = await get_all_user_settings(user_id)

        return {"settings": settings}
    except Exception as e:
        logger.error(f"Error getting all settings: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting settings: {str(e)}")


@router.delete("/{setting_key}")
async def delete_setting(
    setting_key: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete a user setting.

    Args:
        setting_key: Setting key to delete

    Returns:
        Success message
    """
    try:
        user_id = current_user["id"]
        success = await delete_user_setting(user_id, setting_key)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to delete setting")

        return {
            "message": "Setting deleted successfully",
            "setting_key": setting_key
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting setting: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error deleting setting: {str(e)}")
