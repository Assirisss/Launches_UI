"""Offers management router."""
import logging
import sys
from pathlib import Path
from typing import List
from fastapi import APIRouter, HTTPException, status

# Handle imports - support both direct import and package import
try:
    from backend.app.models.offer import OfferCreate, OfferUpdate, OfferResponse
    from backend.app.services.offer_service import (
        create_offer,
        get_offer,
        list_offers,
        update_offer,
        delete_offer,
    )
except ImportError:
    # Fallback for direct file import
    backend_path = Path(__file__).parent.parent.parent
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    from app.models.offer import OfferCreate, OfferUpdate, OfferResponse
    from app.services.offer_service import (
        create_offer,
        get_offer,
        list_offers,
        update_offer,
        delete_offer,
    )

router = APIRouter(tags=["Offers"])

logger = logging.getLogger(__name__)


@router.get("/offers", response_model=List[OfferResponse])
async def get_offers():
    """Get list of all offers."""
    try:
        offers = await list_offers()
        return offers
    except Exception as e:
        logger.error(f"Error getting offers: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve offers: {str(e)}"
        )


@router.get("/offers/{offer_id}", response_model=OfferResponse)
async def get_offer_by_id(offer_id: str):
    """Get an offer by ID."""
    try:
        offer = await get_offer(offer_id)
        if not offer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Offer with id {offer_id} not found"
            )
        return offer
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve offer: {str(e)}"
        )


@router.post("/offers", response_model=OfferResponse, status_code=status.HTTP_201_CREATED)
async def create_new_offer(offer_data: OfferCreate):
    """Create a new offer."""
    try:
        offer = await create_offer(
            title=offer_data.title,
            content=offer_data.content
        )
        return offer
    except Exception as e:
        logger.error(f"Error creating offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create offer: {str(e)}"
        )


@router.put("/offers/{offer_id}", response_model=OfferResponse)
async def update_offer_by_id(offer_id: str, offer_data: OfferUpdate):
    """Update an offer."""
    try:
        # Check if offer exists
        existing = await get_offer(offer_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Offer with id {offer_id} not found"
            )
        
        offer = await update_offer(
            offer_id=offer_id,
            title=offer_data.title,
            content=offer_data.content
        )
        return offer
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update offer: {str(e)}"
        )


@router.delete("/offers/{offer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_offer_by_id(offer_id: str):
    """Delete an offer."""
    try:
        deleted = await delete_offer(offer_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Offer with id {offer_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete offer: {str(e)}"
        )


