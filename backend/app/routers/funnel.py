"""Funnel (CRM) router — contacts, purchases, stats."""
import logging
from typing import Optional, List
from fastapi import APIRouter, HTTPException, status, Depends

from backend.app.models.funnel import (
    FunnelContactCreate,
    FunnelContactUpdate,
    FunnelContactResponse,
    FunnelPromoteToPurchase,
    FunnelStatsResponse,
)
from backend.app.services.funnel_service import (
    create_contact,
    get_contacts,
    update_contact,
    delete_contact,
    promote_to_purchased,
    revert_to_lead,
    get_stats,
)
from backend.app.core.dependencies import get_current_user

router = APIRouter(prefix="/funnel", tags=["Funnel"])
logger = logging.getLogger(__name__)


@router.get("/contacts", response_model=List[FunnelContactResponse])
async def list_contacts(stage: Optional[str] = None, current_user: dict = Depends(get_current_user)):
    """Get contacts, optionally filtered by stage ('lead' or 'purchased')."""
    try:
        contacts = await get_contacts(current_user["id"], stage=stage)
        return contacts
    except Exception as e:
        logger.error(f"Error listing funnel contacts: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/contacts", response_model=FunnelContactResponse, status_code=status.HTTP_201_CREATED)
async def create_new_contact(data: FunnelContactCreate, current_user: dict = Depends(get_current_user)):
    """Create a new funnel contact (lead)."""
    try:
        contact = await create_contact(
            user_id=current_user["id"],
            name=data.name,
            contact=data.contact,
            telegram=data.telegram,
            notes=data.notes,
        )
        return contact
    except Exception as e:
        logger.error(f"Error creating funnel contact: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/contacts/{contact_id}", response_model=FunnelContactResponse)
async def update_existing_contact(contact_id: str, data: FunnelContactUpdate, current_user: dict = Depends(get_current_user)):
    """Update a funnel contact."""
    try:
        result = await update_contact(
            contact_id=contact_id,
            user_id=current_user["id"],
            name=data.name,
            contact=data.contact,
            telegram=data.telegram,
            notes=data.notes,
        )
        if not result:
            raise HTTPException(status_code=404, detail="Contact not found")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating funnel contact: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_existing_contact(contact_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a funnel contact."""
    try:
        deleted = await delete_contact(contact_id, current_user["id"])
        if not deleted:
            raise HTTPException(status_code=404, detail="Contact not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting funnel contact: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/contacts/{contact_id}/purchase", response_model=FunnelContactResponse)
async def promote_contact(contact_id: str, data: FunnelPromoteToPurchase, current_user: dict = Depends(get_current_user)):
    """Promote a contact to 'purchased' stage with a purchase amount."""
    try:
        result = await promote_to_purchased(contact_id, current_user["id"], data.purchase_amount)
        if not result:
            raise HTTPException(status_code=404, detail="Contact not found")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error promoting funnel contact: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/contacts/{contact_id}/revert", response_model=FunnelContactResponse)
async def revert_contact(contact_id: str, current_user: dict = Depends(get_current_user)):
    """Revert a contact back to 'lead' stage."""
    try:
        result = await revert_to_lead(contact_id, current_user["id"])
        if not result:
            raise HTTPException(status_code=404, detail="Contact not found")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reverting funnel contact: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/stats", response_model=FunnelStatsResponse)
async def funnel_stats(current_user: dict = Depends(get_current_user)):
    """Get funnel statistics for the current user."""
    try:
        stats = await get_stats(current_user["id"])
        return stats
    except Exception as e:
        logger.error(f"Error getting funnel stats: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
