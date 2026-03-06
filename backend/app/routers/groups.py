"""Groups management router."""
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, status, Query

from backend.app.core.dependencies import get_current_user, require_super_admin
from backend.app.models.group import (
    GroupCreate,
    GroupResponse,
    JoinGroupRequest,
    JoinGroupResponse,
    LeaveGroupResponse,
    RegenerateInviteCodeResponse,
    GroupMember,
)
from backend.app.services import group_service

router = APIRouter(prefix="/groups", tags=["Groups"])

logger = logging.getLogger(__name__)


def _require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Require admin or super_admin role."""
    if current_user.get("role") not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуются права администратора"
        )
    return current_user


# --- Group CRUD ---

@router.post("", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
async def create_group(data: GroupCreate, admin_user: dict = Depends(_require_admin)):
    """Create a new group (admin only). The admin becomes the owner."""
    try:
        group = await group_service.create_group(
            name=data.name,
            owner_id=admin_user["id"]
        )
        return group
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating group: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/my", response_model=Optional[GroupResponse])
async def get_my_group(current_user: dict = Depends(get_current_user)):
    """Get the current user's group info."""
    try:
        group = await group_service.get_user_group_info(current_user["id"])
        return group
    except Exception as e:
        logger.error(f"Error getting user group: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/join", response_model=JoinGroupResponse)
async def join_group(data: JoinGroupRequest, current_user: dict = Depends(get_current_user)):
    """Join a group by invite code."""
    try:
        group = await group_service.join_group(
            user_id=current_user["id"],
            invite_code=data.invite_code.strip().upper()
        )
        return {"message": f"Вы присоединились к группе «{group['name']}»", "group": group}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error joining group: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/leave", response_model=LeaveGroupResponse)
async def leave_group(current_user: dict = Depends(get_current_user)):
    """Leave current group. Owner cannot leave."""
    try:
        await group_service.leave_group(current_user["id"])
        return {"message": "Вы покинули группу"}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error leaving group: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{group_id}/members")
async def get_group_members(group_id: str, current_user: dict = Depends(get_current_user)):
    """Get members of a group. Only owner or super_admin can view."""
    try:
        # Check access: owner or super_admin
        group = await group_service.get_group(group_id)
        if not group:
            raise HTTPException(status_code=404, detail="Группа не найдена")

        is_owner = group["owner_id"] == current_user["id"]
        is_super = current_user.get("role") == "super_admin"

        if not is_owner and not is_super:
            raise HTTPException(status_code=403, detail="Нет доступа к участникам этой группы")

        members = await group_service.get_group_members(group_id)
        return {"members": members, "count": len(members)}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting group members: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/{group_id}/members/{user_id}")
async def remove_member(group_id: str, user_id: str, current_user: dict = Depends(get_current_user)):
    """Remove a member from group. Only owner can do this."""
    try:
        success = await group_service.remove_member(
            group_id=group_id,
            user_id=user_id,
            admin_id=current_user["id"]
        )
        if not success:
            raise HTTPException(status_code=404, detail="Участник не найден в этой группе")
        return {"message": "Участник удалён из группы"}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error removing member: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/{group_id}/regenerate-code", response_model=RegenerateInviteCodeResponse)
async def regenerate_invite_code(group_id: str, current_user: dict = Depends(get_current_user)):
    """Regenerate invite code. Only owner can do this."""
    try:
        new_code = await group_service.regenerate_invite_code(
            group_id=group_id,
            owner_id=current_user["id"]
        )
        return {"message": "Инвайт-код обновлён", "invite_code": new_code}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error regenerating invite code: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# --- Super Admin endpoints ---

@router.get("")
async def list_all_groups(super_admin: dict = Depends(require_super_admin)):
    """List all groups (super admin only)."""
    try:
        groups = await group_service.list_groups()
        return {"groups": groups, "count": len(groups)}
    except Exception as e:
        logger.error(f"Error listing groups: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/{group_id}")
async def delete_group(group_id: str, super_admin: dict = Depends(require_super_admin)):
    """Delete a group (super admin only)."""
    try:
        success = await group_service.delete_group(group_id)
        if not success:
            raise HTTPException(status_code=404, detail="Группа не найдена")
        return {"message": "Группа удалена"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting group: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
