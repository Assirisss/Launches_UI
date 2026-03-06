"""Materials management router."""
import logging
import sys
import mimetypes
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

# Handle imports - support both direct import and package import
try:
    from backend.app.models.material import MaterialResponse
    from backend.app.services.material_service import (
        create_material,
        get_material,
        list_materials,
        delete_material,
        get_material_file_path,
        MATERIALS_DIR,
    )
    from backend.app.core.dependencies import get_current_user
    from backend.app.services import folder_service
except ImportError:
    # Fallback for direct file import
    backend_path = Path(__file__).parent.parent.parent
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    from app.models.material import MaterialResponse
    from app.services.material_service import (
        create_material,
        get_material,
        list_materials,
        delete_material,
        get_material_file_path,
        MATERIALS_DIR,
    )
    from app.core.dependencies import get_current_user
    from app.services import folder_service

router = APIRouter(prefix="/materials", tags=["Materials"])

logger = logging.getLogger(__name__)


@router.get("", response_model=List[MaterialResponse])
async def get_materials_list(current_user: dict = Depends(get_current_user)):
    """Get list of all materials for the current user."""
    try:
        materials = await list_materials(current_user["id"], group_id=current_user.get("group_id"))
        return materials
    except Exception as e:
        logger.error(f"Error getting materials: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve materials"
        )


@router.get("/{material_id}", response_model=MaterialResponse)
async def get_material_by_id(material_id: str, current_user: dict = Depends(get_current_user)):
    """Get a material by ID for the current user."""
    try:
        material = await get_material(material_id, current_user["id"])
        if not material:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Material with id {material_id} not found"
            )
        return material
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting material: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve material"
        )


@router.post("/upload", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED)
async def upload_material(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """Upload a new material file."""
    try:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Filename is required"
            )

        # Read file content
        content = await file.read()
        file_size = len(content)

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File is empty"
            )

        # Generate material ID
        import uuid
        material_id = str(uuid.uuid4())

        # Determine file path
        file_path_obj = get_material_file_path(material_id, file.filename, current_user["id"])
        
        # Save file to disk
        file_path_obj.parent.mkdir(parents=True, exist_ok=True)
        file_path_obj.write_bytes(content)

        # Determine MIME type
        mime_type, _ = mimetypes.guess_type(file.filename)

        # Use provided name or filename (without extension) as name
        material_name = name or (file.filename.rsplit('.', 1)[0] if '.' in file.filename else file.filename)

        # Store relative path for database
        relative_path = f"{current_user['id']}/{material_id}_{file.filename}"

        # Create material record (pass the same material_id used for file path!)
        material = await create_material(
            name=material_name,
            filename=file.filename,
            file_path=relative_path,
            file_size=file_size,
            user_id=current_user["id"],
            mime_type=mime_type,
            material_id=material_id
        )

        logger.info(f"Material uploaded: {material_id} by user {current_user['id']}")
        return material

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading material: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload material"
        )


@router.get("/{material_id}/download")
async def download_material(material_id: str, current_user: dict = Depends(get_current_user)):
    """Download a material file."""
    try:
        material = await get_material(material_id, current_user["id"])
        if not material:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Material with id {material_id} not found"
            )

        # Build full file path
        file_path = MATERIALS_DIR / material["file_path"]
        
        if not file_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Material file not found on disk"
            )

        # Return file response
        return FileResponse(
            path=str(file_path),
            filename=material["filename"],
            media_type=material.get("mime_type") or "application/octet-stream"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error downloading material: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to download material"
        )


@router.delete("/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_material_by_id(material_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a material for the current user."""
    try:
        deleted = await delete_material(material_id, current_user["id"])
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Material with id {material_id} not found"
            )
        logger.info(f"Material deleted: {material_id} by user {current_user['id']}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting material: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete material"
        )


class MoveMaterialToFolder(BaseModel):
    """Request model for moving a material to a folder."""
    folder_id: Optional[str] = Field(None, description="Folder ID (null to remove from folder)")


@router.put("/{material_id}/folder")
async def move_material_to_folder(
    material_id: str,
    request: MoveMaterialToFolder,
    current_user: dict = Depends(get_current_user)
):
    """
    Move a material to a folder or remove from folder.

    Args:
        material_id: Material ID
        request: Request body with folder_id (or null to remove from folder)
        current_user: Current authenticated user

    Returns:
        Success message
    """
    try:
        success = await folder_service.move_material_to_folder(
            material_id=material_id,
            user_id=current_user["id"],
            folder_id=request.folder_id
        )

        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Material {material_id} or folder not found, or material is system material"
            )

        action = "removed from folder" if request.folder_id is None else f"moved to folder {request.folder_id}"
        return {
            "message": f"Material {material_id} {action}",
            "material_id": material_id,
            "folder_id": request.folder_id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error moving material to folder: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to move material"
        )

