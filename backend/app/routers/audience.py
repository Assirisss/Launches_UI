"""Audience analysis router — subscribers, questionnaire template, answers, LLM report."""
import logging
from typing import List
from fastapi import APIRouter, HTTPException, status, Depends

from backend.app.models.audience import (
    SubscriberCreate, SubscriberUpdate, SubscriberResponse,
    TemplateUpsert, TemplateResponse,
    AnswersUpsert, AnswersResponse,
    AudienceReport,
)
from backend.app.services import audience_service
from backend.app.core.dependencies import get_current_user

router = APIRouter(prefix="/audience", tags=["Audience"])
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Subscribers
# ---------------------------------------------------------------------------

@router.get("/subscribers", response_model=List[SubscriberResponse])
async def list_subscribers(current_user: dict = Depends(get_current_user)):
    try:
        return await audience_service.get_subscribers(current_user["id"])
    except Exception as e:
        logger.error(f"Error listing subscribers: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/subscribers", response_model=SubscriberResponse, status_code=status.HTTP_201_CREATED)
async def create_subscriber(data: SubscriberCreate, current_user: dict = Depends(get_current_user)):
    try:
        return await audience_service.create_subscriber(
            user_id=current_user["id"],
            name=data.name,
            contact=data.contact,
            notes=data.notes,
        )
    except Exception as e:
        logger.error(f"Error creating subscriber: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/subscribers/{subscriber_id}", response_model=SubscriberResponse)
async def update_subscriber(subscriber_id: str, data: SubscriberUpdate, current_user: dict = Depends(get_current_user)):
    try:
        result = await audience_service.update_subscriber(
            sub_id=subscriber_id,
            user_id=current_user["id"],
            name=data.name,
            contact=data.contact,
            notes=data.notes,
        )
        if not result:
            raise HTTPException(status_code=404, detail="Подписчик не найден")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating subscriber: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/subscribers/{subscriber_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subscriber(subscriber_id: str, current_user: dict = Depends(get_current_user)):
    try:
        deleted = await audience_service.delete_subscriber(subscriber_id, current_user["id"])
        if not deleted:
            raise HTTPException(status_code=404, detail="Подписчик не найден")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting subscriber: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ---------------------------------------------------------------------------
# Questionnaire Template
# ---------------------------------------------------------------------------

@router.get("/template", response_model=TemplateResponse)
async def get_template(current_user: dict = Depends(get_current_user)):
    tmpl = await audience_service.get_template(current_user["id"])
    if not tmpl:
        raise HTTPException(status_code=404, detail="Шаблон не найден")
    return tmpl


@router.post("/template", response_model=TemplateResponse)
async def save_template(data: TemplateUpsert, current_user: dict = Depends(get_current_user)):
    try:
        questions = [q.model_dump() for q in data.questions]
        return await audience_service.upsert_template(
            user_id=current_user["id"],
            title=data.title,
            questions=questions,
        )
    except Exception as e:
        logger.error(f"Error saving template: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ---------------------------------------------------------------------------
# Answers
# ---------------------------------------------------------------------------

@router.get("/subscribers/{subscriber_id}/answers", response_model=AnswersResponse)
async def get_answers(subscriber_id: str, current_user: dict = Depends(get_current_user)):
    ans = await audience_service.get_answers(current_user["id"], subscriber_id)
    if not ans:
        raise HTTPException(status_code=404, detail="Ответы не найдены")
    return ans


@router.post("/subscribers/{subscriber_id}/answers", response_model=AnswersResponse)
async def save_answers(subscriber_id: str, data: AnswersUpsert, current_user: dict = Depends(get_current_user)):
    try:
        return await audience_service.upsert_answers(
            user_id=current_user["id"],
            subscriber_id=subscriber_id,
            answers=data.answers,
            call_notes=data.call_notes,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error saving answers: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

@router.post("/analyze", response_model=AudienceReport)
async def analyze_audience(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        return await audience_service.analyze_audience(user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error analyzing audience: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
