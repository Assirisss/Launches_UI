"""Experts management router."""
import logging
import sys
from pathlib import Path
from typing import List
from fastapi import APIRouter, HTTPException, status

# Handle imports - support both direct import and package import
try:
    from backend.app.models.expert import ExpertCreate, ExpertUpdate, ExpertResponse
    from backend.app.services.expert_service import (
        create_expert,
        get_expert,
        list_experts,
        update_expert,
        delete_expert,
    )
except ImportError:
    # Fallback for direct file import
    backend_path = Path(__file__).parent.parent.parent
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    from app.models.expert import ExpertCreate, ExpertUpdate, ExpertResponse
    from app.services.expert_service import (
        create_expert,
        get_expert,
        list_experts,
        update_expert,
        delete_expert,
    )

router = APIRouter(tags=["Experts"])

logger = logging.getLogger(__name__)


@router.get("/experts", response_model=List[ExpertResponse])
async def get_experts():
    """Get list of all experts."""
    try:
        experts = await list_experts()
        return experts
    except Exception as e:
        logger.error(f"Error getting experts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve experts: {str(e)}"
        )


@router.get("/experts/{expert_id}", response_model=ExpertResponse)
async def get_expert_by_id(expert_id: str):
    """Get an expert by ID."""
    try:
        expert = await get_expert(expert_id)
        if not expert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )
        return expert
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve expert: {str(e)}"
        )


@router.post("/experts", response_model=ExpertResponse, status_code=status.HTTP_201_CREATED)
async def create_new_expert(expert_data: ExpertCreate):
    """Create a new expert."""
    try:
        expert = await create_expert(
            name=expert_data.name,
            description=expert_data.description,
            telegram=expert_data.telegram,
            youtube=expert_data.youtube,
            niche=expert_data.niche,
            priority=expert_data.priority
        )
        return expert
    except Exception as e:
        logger.error(f"Error creating expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create expert: {str(e)}"
        )


@router.put("/experts/{expert_id}", response_model=ExpertResponse)
async def update_expert_by_id(expert_id: str, expert_data: ExpertUpdate):
    """Update an expert."""
    try:
        # Check if expert exists
        existing = await get_expert(expert_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )
        
        expert = await update_expert(
            expert_id=expert_id,
            name=expert_data.name,
            description=expert_data.description,
            telegram=expert_data.telegram,
            youtube=expert_data.youtube,
            niche=expert_data.niche,
            priority=expert_data.priority
        )
        return expert
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update expert: {str(e)}"
        )


@router.delete("/experts/{expert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expert_by_id(expert_id: str):
    """Delete an expert."""
    try:
        deleted = await delete_expert(expert_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete expert: {str(e)}"
        )
