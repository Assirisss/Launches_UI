"""Admin router for system-wide configuration."""
import logging
from typing import Dict, Any
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel

from backend.app.core.dependencies import get_current_user
from backend.app.services.system_prompts_service import (
    get_system_prompt,
    save_system_prompt,
    get_all_system_prompts,
    delete_system_prompt
)

router = APIRouter(prefix="/admin", tags=["Admin"])

logger = logging.getLogger(__name__)


# Dependency для проверки роли admin
def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """
    Require current user to have admin role.

    Args:
        current_user: Current user from JWT token

    Returns:
        Current user dict if admin

    Raises:
        HTTPException 403 if not admin
    """
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required. Only administrators can access this resource."
        )
    return current_user


class PromptData(BaseModel):
    """System prompt data model."""
    data: Dict[str, Any]


# === System Prompts Endpoints ===

@router.get("/prompts")
async def get_all_prompts(current_user: dict = Depends(get_current_user)):
    """
    Get all system prompt configurations.

    Available to all authenticated users (read-only for non-admins).

    Returns:
        Dict of all system prompts, keyed by block_name
    """
    try:
        prompts = await get_all_system_prompts()
        return {"prompts": prompts}
    except Exception as e:
        logger.error(f"Error getting all system prompts: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting system prompts: {str(e)}"
        )


@router.get("/prompts/{block_name}")
async def get_prompt(
    block_name: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Get system prompt configuration for a specific block.

    Available to all authenticated users (read-only for non-admins).

    Args:
        block_name: Block name ('offer', 'post_writer', 'objection_handler')

    Returns:
        Prompt configuration or 404 if not found
    """
    try:
        prompt = await get_system_prompt(block_name)

        if prompt is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System prompt for block '{block_name}' not found"
            )

        return {
            "block_name": block_name,
            "data": prompt
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting system prompt for {block_name}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting system prompt: {str(e)}"
        )


@router.put("/prompts/{block_name}")
async def save_prompt(
    block_name: str,
    prompt_data: PromptData,
    admin_user: dict = Depends(require_admin)
):
    """
    Save or update system prompt configuration for a block.

    Admin only.

    Args:
        block_name: Block name ('offer', 'post_writer', 'objection_handler')
        prompt_data: Prompt configuration data

    Returns:
        Success message
    """
    try:
        # Validate block_name
        valid_blocks = ['offer', 'post_writer', 'objection_handler']
        if block_name not in valid_blocks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid block_name. Must be one of: {', '.join(valid_blocks)}"
            )

        success = await save_system_prompt(block_name, prompt_data.data)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to save system prompt"
            )

        return {
            "message": f"System prompt for '{block_name}' saved successfully",
            "block_name": block_name
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving system prompt for {block_name}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error saving system prompt: {str(e)}"
        )


@router.delete("/prompts/{block_name}")
async def delete_prompt(
    block_name: str,
    admin_user: dict = Depends(require_admin)
):
    """
    Delete system prompt configuration for a block.

    Admin only.

    Args:
        block_name: Block name to delete

    Returns:
        Success message
    """
    try:
        success = await delete_system_prompt(block_name)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete system prompt"
            )

        return {
            "message": f"System prompt for '{block_name}' deleted successfully",
            "block_name": block_name
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting system prompt for {block_name}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting system prompt: {str(e)}"
        )
