"""Folders API router."""
import logging
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field

from backend.app.core.dependencies import get_current_user
from backend.app.services import folder_service

router = APIRouter()
logger = logging.getLogger(__name__)


# Request/Response models
class FolderCreate(BaseModel):
    """Request model for creating a folder."""
    name: str = Field(..., min_length=1, max_length=255, description="Folder name")
    color: Optional[str] = Field(None, max_length=50, description="Folder color (hex or name)")


class FolderUpdate(BaseModel):
    """Request model for updating a folder."""
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Folder name")
    color: Optional[str] = Field(None, max_length=50, description="Folder color")
    position: Optional[int] = Field(None, ge=0, description="Folder position in list")


class MoveExpertToFolder(BaseModel):
    """Request model for moving an expert to a folder."""
    folder_id: Optional[str] = Field(None, description="Folder ID (null to remove from folder)")


class FolderResponse(BaseModel):
    """Response model for folder data."""
    id: str
    name: str
    user_id: str
    color: Optional[str]
    position: int
    expert_count: int
    created_at: str
    updated_at: str


@router.post("/folders", response_model=FolderResponse, status_code=status.HTTP_201_CREATED)
async def create_folder(
    request: FolderCreate,
    current_user: dict = Depends(get_current_user)
):
    """
    Create a new folder.

    Args:
        request: Folder creation data
        current_user: Current authenticated user

    Returns:
        Created folder data
    """
    try:
        folder = await folder_service.create_folder(
            name=request.name,
            user_id=current_user["id"],
            color=request.color
        )
        return folder
    except Exception as e:
        logger.error(f"Error creating folder: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create folder"
        )


@router.get("/folders", response_model=List[FolderResponse])
async def get_folders(current_user: dict = Depends(get_current_user)):
    """
    Get all folders for the current user.

    Args:
        current_user: Current authenticated user

    Returns:
        List of folders with expert counts
    """
    try:
        folders = await folder_service.get_folders(current_user["id"])
        return folders
    except Exception as e:
        logger.error(f"Error getting folders: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get folders"
        )


@router.get("/folders/{folder_id}", response_model=FolderResponse)
async def get_folder(
    folder_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Get a specific folder.

    Args:
        folder_id: Folder ID
        current_user: Current authenticated user

    Returns:
        Folder data
    """
    try:
        folder = await folder_service.get_folder(folder_id, current_user["id"])
        if not folder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Folder {folder_id} not found"
            )
        return folder
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting folder: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get folder"
        )


@router.put("/folders/{folder_id}", response_model=FolderResponse)
async def update_folder(
    folder_id: str,
    request: FolderUpdate,
    current_user: dict = Depends(get_current_user)
):
    """
    Update a folder.

    Args:
        folder_id: Folder ID
        request: Folder update data
        current_user: Current authenticated user

    Returns:
        Updated folder data
    """
    try:
        folder = await folder_service.update_folder(
            folder_id=folder_id,
            user_id=current_user["id"],
            name=request.name,
            color=request.color,
            position=request.position
        )

        if not folder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Folder {folder_id} not found"
            )

        return folder
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating folder: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update folder"
        )


@router.delete("/folders/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_folder(
    folder_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete a folder (experts in it will be moved to "no folder").

    Args:
        folder_id: Folder ID
        current_user: Current authenticated user

    Returns:
        No content
    """
    try:
        deleted = await folder_service.delete_folder(folder_id, current_user["id"])
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Folder {folder_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting folder: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete folder"
        )


@router.put("/experts/{expert_id}/folder")
async def move_expert_to_folder(
    expert_id: str,
    request: MoveExpertToFolder,
    current_user: dict = Depends(get_current_user)
):
    """
    Move an expert to a folder or remove from folder.

    Args:
        expert_id: Expert ID
        request: Folder ID (or null to remove from folder)
        current_user: Current authenticated user

    Returns:
        Success message
    """
    try:
        success = await folder_service.move_expert_to_folder(
            expert_id=expert_id,
            user_id=current_user["id"],
            folder_id=request.folder_id
        )

        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert {expert_id} or folder not found"
            )

        action = "removed from folder" if request.folder_id is None else f"moved to folder {request.folder_id}"
        return {
            "message": f"Expert {expert_id} {action}",
            "expert_id": expert_id,
            "folder_id": request.folder_id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error moving expert to folder: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to move expert"
        )
