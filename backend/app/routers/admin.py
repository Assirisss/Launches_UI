"""Admin router for system-wide configuration."""
import logging
from typing import Dict, Any
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel

from backend.app.core.dependencies import get_current_user, require_super_admin
from backend.app.models.user import (
    AssignAdminRequest,
    AssignAdminResponse,
    AssignProRequest,
    AssignProResponse,
    UserRole,
    ChangeRoleRequest,
    ChangeRoleResponse
)
from backend.app.services.system_prompts_service import (
    get_system_prompt,
    save_system_prompt,
    get_all_system_prompts,
    delete_system_prompt
)
from backend.app.services.user_service import get_user_by_email

router = APIRouter(prefix="/admin", tags=["Admin"])

logger = logging.getLogger(__name__)


# Dependency для проверки роли admin
def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """
    Require current user to have admin or super admin role.

    Args:
        current_user: Current user from JWT token

    Returns:
        Current user dict if admin or super admin

    Raises:
        HTTPException 403 if not admin or super admin
    """
    if current_user.get("role") not in ["admin", "super_admin"]:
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
async def get_all_prompts(
    super_admin_user: dict = Depends(require_super_admin),
    group_id: str = None
):
    """
    Get all system prompt configurations.

    Super admin only.
    Returns group-specific prompts merged with global fallbacks.
    """
    try:
        # Super admin can override group_id via query param
        effective_group_id = group_id if super_admin_user.get("role") == "super_admin" and group_id else super_admin_user.get("group_id")
        prompts = await get_all_system_prompts(group_id=effective_group_id)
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
    super_admin_user: dict = Depends(require_super_admin),
    group_id: str = None
):
    """
    Get system prompt configuration for a specific block.
    Super admin only.
    Returns group-specific prompt with fallback to global.
    """
    try:
        effective_group_id = group_id if super_admin_user.get("role") == "super_admin" and group_id else super_admin_user.get("group_id")
        prompt = await get_system_prompt(block_name, group_id=effective_group_id)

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
    super_admin_user: dict = Depends(require_super_admin)
):
    """
    Save or update system prompt configuration for a block.

    Super admin only.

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

        admin_group_id = super_admin_user.get("group_id")
        success = await save_system_prompt(block_name, prompt_data.data, group_id=admin_group_id)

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
    super_admin_user: dict = Depends(require_super_admin)
):
    """
    Delete system prompt configuration for a block.

    Super admin only.

    Args:
        block_name: Block name to delete

    Returns:
        Success message
    """
    try:
        admin_group_id = super_admin_user.get("group_id")
        success = await delete_system_prompt(block_name, group_id=admin_group_id)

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


# === Role Management Endpoints ===

@router.post("/assign-admin", response_model=AssignAdminResponse)
async def assign_admin_role(
    request: AssignAdminRequest,
    super_admin: dict = Depends(require_super_admin)
):
    """Assign admin role to a user by email. Super admin only."""
    from backend.app.services.user_service import update_user_role

    # Найти пользователя по email
    user = await get_user_by_email(request.email)
    if not user:
        raise HTTPException(404, f"User with email '{request.email}' not found")

    # Проверить текущую роль
    if user.get("role") in ["admin", "super_admin"]:
        raise HTTPException(400, f"User already has role '{user.get('role')}'")

    # Обновить роль на admin
    updated_user = await update_user_role(user["id"], UserRole.ADMIN)
    if not updated_user:
        raise HTTPException(500, "Failed to update user role")

    # Логирование
    logger.info(
        f"Super admin {super_admin.get('username')} assigned admin role "
        f"to {updated_user['username']} ({updated_user['email']})"
    )

    return {
        "message": f"Admin role successfully assigned to {updated_user['email']}",
        "user": updated_user
    }


@router.post("/assign-pro", response_model=AssignProResponse)
async def assign_pro_role(
    request: AssignProRequest,
    admin_user: dict = Depends(require_admin)
):
    """
    Assign pro role to a user by email.

    Available to admin, pro, and super_admin roles.
    Pro role has same permissions as admin role.
    """
    from backend.app.services.user_service import update_user_role

    # Найти пользователя по email
    user = await get_user_by_email(request.email)
    if not user:
        raise HTTPException(404, f"User with email '{request.email}' not found")

    # Проверить, не пытается ли пользователь выдать роль самому себе
    if user["email"] == admin_user.get("email"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot assign pro role to yourself"
        )

    # Проверить текущую роль
    current_role = user.get("role")
    if current_role in ["admin", "pro", "super_admin"]:
        raise HTTPException(
            400,
            f"User already has elevated role '{current_role}'. "
            f"To change role, use /change-role endpoint (super admin only)."
        )

    # Обновить роль на pro
    updated_user = await update_user_role(user["id"], UserRole.PRO)
    if not updated_user:
        raise HTTPException(500, "Failed to update user role")

    # Логирование
    logger.info(
        f"Admin {admin_user.get('username')} (role: {admin_user.get('role')}) "
        f"assigned pro role to {updated_user['username']} ({updated_user['email']})"
    )

    return {
        "message": f"Pro role successfully assigned to {updated_user['email']}",
        "user": updated_user
    }


@router.post("/change-role", response_model=ChangeRoleResponse)
async def change_user_role(
    request: ChangeRoleRequest,
    super_admin: dict = Depends(require_super_admin)
):
    """
    Change user role. Super admin only.

    Can assign any role except super_admin (which can only be set manually in DB).
    """
    from backend.app.services.user_service import update_user_role

    # Запретить назначение super_admin роли через API
    if request.role == UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin role can only be assigned manually in the database"
        )

    # Найти пользователя по email
    user = await get_user_by_email(request.email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with email '{request.email}' not found"
        )

    # Проверить, не пытается ли супер админ изменить свою собственную роль
    if user["email"] == super_admin.get("email"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot change your own role"
        )

    # Проверить текущую роль
    current_role = user.get("role")
    if current_role == request.role.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User already has role '{request.role.value}'"
        )

    # Запретить изменение роли другого super_admin
    if current_role == "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot change super admin role"
        )

    # Обновить роль
    updated_user = await update_user_role(user["id"], request.role)
    if not updated_user:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update user role"
        )

    # Логирование
    logger.info(
        f"Super admin {super_admin.get('username')} changed role for "
        f"{updated_user['username']} ({updated_user['email']}) "
        f"from '{current_role}' to '{request.role.value}'"
    )

    return {
        "message": f"Role successfully changed to {request.role.value} for {updated_user['email']}",
        "user": updated_user
    }
