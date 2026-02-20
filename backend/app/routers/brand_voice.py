"""Router for Brand Voice (Style of Voice) endpoints."""

import logging
from fastapi import APIRouter, Depends, HTTPException

from backend.app.core.dependencies import get_current_user
from backend.app.models.brand_voice import BrandVoiceAnalyzeRequest, BrandVoiceResponse
from backend.app.services.brand_voice_service import (
    get_all_brand_voices,
    save_brand_voice,
    analyze_brand_voice,
    delete_brand_voice,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/brand-voice", tags=["BrandVoice"])


@router.get("/")
async def get_brand_voices_endpoint(current_user: dict = Depends(get_current_user)):
    """Get all saved Brand DNA entries for the current user."""
    user_id = current_user["id"]
    return await get_all_brand_voices(user_id)


@router.post("/analyze")
async def analyze_brand_voice_endpoint(
    request: BrandVoiceAnalyzeRequest,
    current_user: dict = Depends(get_current_user),
):
    """Analyze posts and generate Brand DNA via LLM."""
    user_id = current_user["id"]

    if not request.posts.strip():
        raise HTTPException(status_code=400, detail="Посты не могут быть пустыми")

    try:
        brand_dna = await analyze_brand_voice(request.posts)
    except Exception as e:
        logger.error(f"Brand voice analysis failed for user {user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка анализа: {str(e)}")

    name = request.name or "Мой стиль"

    result = await save_brand_voice(
        user_id=user_id,
        name=name,
        source_posts=request.posts,
        brand_dna=brand_dna,
    )

    return result


@router.delete("/{brand_voice_id}")
async def delete_brand_voice_endpoint(
    brand_voice_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a Brand DNA entry."""
    user_id = current_user["id"]
    deleted = await delete_brand_voice(brand_voice_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    return {"ok": True}
