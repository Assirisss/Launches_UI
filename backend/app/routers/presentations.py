"""Presentations management router."""
import os
import uuid
import logging
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File
import httpx

from backend.app.core.dependencies import get_current_user, get_current_active_admin
from backend.app.models.presentation import (
    PresentationCreate,
    PresentationUpdate,
    PresentationResponse,
    PresentationListItem,
    ShareRequest,
    TemplateCreate,
    TemplateResponse,
    GenerateContentRequest,
    GenerateContentResponse,
)
from backend.app.services import presentation_service

router = APIRouter(prefix="/presentations", tags=["Presentations"])

logger = logging.getLogger(__name__)

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = os.getenv("DEEPSEEK_API_URL", "https://api.deepseek.com")

PRESENTATIONS_UPLOAD_DIR = Path("presentations_uploads")


# --- Presentations CRUD ---

@router.post("", response_model=PresentationResponse, status_code=status.HTTP_201_CREATED)
async def create_presentation(data: PresentationCreate, current_user: dict = Depends(get_current_user)):
    """Create a new presentation."""
    try:
        result = await presentation_service.create_presentation(
            user_id=current_user["id"],
            title=data.title,
            slides_data=data.slides_data,
        )
        return result
    except Exception as e:
        logger.error(f"Error creating presentation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("", response_model=List[PresentationListItem])
async def list_presentations(current_user: dict = Depends(get_current_user)):
    """List all presentations for the current user."""
    try:
        return await presentation_service.list_presentations(current_user["id"])
    except Exception as e:
        logger.error(f"Error listing presentations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/templates", response_model=List[TemplateResponse])
async def list_templates(current_user: dict = Depends(get_current_user)):
    """List templates available to the user (group-specific + global)."""
    try:
        return await presentation_service.list_templates(group_id=current_user.get("group_id"))
    except Exception as e:
        logger.error(f"Error listing templates: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/shared", response_model=List[PresentationListItem])
async def list_shared_presentations(current_user: dict = Depends(get_current_user)):
    """List shared presentations visible to the user (group-specific + global)."""
    try:
        return await presentation_service.list_shared_presentations(group_id=current_user.get("group_id"))
    except Exception as e:
        logger.error(f"Error listing shared presentations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{pres_id}", response_model=PresentationResponse)
async def get_presentation(pres_id: str, current_user: dict = Depends(get_current_user)):
    """Get a presentation by ID (own or shared)."""
    result = await presentation_service.get_presentation(pres_id, current_user["id"])
    if not result:
        result = await presentation_service.get_shared_presentation(pres_id, group_id=current_user.get("group_id"))
    if not result:
        raise HTTPException(status_code=404, detail="Презентация не найдена")
    return result


@router.put("/{pres_id}", response_model=PresentationResponse)
async def update_presentation(pres_id: str, data: PresentationUpdate, current_user: dict = Depends(get_current_user)):
    """Update a presentation."""
    result = await presentation_service.update_presentation(
        pres_id=pres_id,
        user_id=current_user["id"],
        title=data.title,
        slides_data=data.slides_data,
        thumbnail=data.thumbnail,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Презентация не найдена")
    return result


@router.delete("/{pres_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_presentation(pres_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a presentation."""
    deleted = await presentation_service.delete_presentation(pres_id, current_user["id"])
    if not deleted:
        raise HTTPException(status_code=404, detail="Презентация не найдена")


@router.post("/{pres_id}/share", response_model=PresentationResponse)
async def toggle_share(pres_id: str, data: ShareRequest, current_user: dict = Depends(get_current_active_admin)):
    """Toggle shared status of a presentation (admin only, own presentations)."""
    result = await presentation_service.toggle_shared(pres_id, current_user["id"], data.is_shared, group_id=current_user.get("group_id"))
    if not result:
        raise HTTPException(status_code=404, detail="Презентация не найдена")
    return result


# --- AI Content Generation ---

@router.post("/generate-content", response_model=GenerateContentResponse)
async def generate_content(data: GenerateContentRequest, current_user: dict = Depends(get_current_user)):
    """Generate slide content using DeepSeek API."""
    if not DEEPSEEK_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DeepSeek API ключ не настроен."
        )

    system_prompt = """Ты — эксперт по созданию презентаций на русском языке.
Пользователь даёт тему и контекст слайда. Твоя задача — сгенерировать текст для слайда презентации.

Правила:
1. Пиши кратко и по делу — текст должен помещаться на слайде.
2. Используй заголовок (1 строка) и 3-5 тезисов/буллетов.
3. Формат ответа:

ЗАГОЛОВОК: [заголовок слайда]

• [тезис 1]
• [тезис 2]
• [тезис 3]
• [тезис 4]
• [тезис 5]

Если пользователь указал контекст — учитывай его. Пиши на русском языке."""

    user_prompt = f"Тема: {data.topic}"
    if data.slide_context:
        user_prompt += f"\nКонтекст слайда: {data.slide_context}"

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            api_response = await client.post(
                f"{DEEPSEEK_API_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "deepseek-chat",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "max_tokens": 1000,
                    "temperature": 0.7
                }
            )

            if api_response.status_code != 200:
                logger.error(f"DeepSeek API error: {api_response.status_code} - {api_response.text}")
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Ошибка DeepSeek API: {api_response.status_code}"
                )

            result_data = api_response.json()
            content = result_data["choices"][0]["message"]["content"]
            return GenerateContentResponse(content=content)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating content: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка генерации контента: {str(e)}")


# --- Image Upload ---

@router.post("/upload-image")
async def upload_image(file: UploadFile = File(...), current_user: dict = Depends(get_current_user)):
    """Upload an image for use in slides."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Имя файла обязательно")

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Файл пустой")

    # Validate image type
    allowed_types = {"image/png", "image/jpeg", "image/gif", "image/webp", "image/svg+xml"}
    if file.content_type and file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Допустимы только изображения (PNG, JPEG, GIF, WebP, SVG)")

    file_id = str(uuid.uuid4())
    safe_filename = "".join(c for c in file.filename if c.isalnum() or c in ".-_ ").strip()
    user_dir = PRESENTATIONS_UPLOAD_DIR / current_user["id"]
    user_dir.mkdir(parents=True, exist_ok=True)

    file_path = user_dir / f"{file_id}_{safe_filename}"
    file_path.write_bytes(content)

    # Return URL that can be served via static files
    url = f"/presentations_uploads/{current_user['id']}/{file_id}_{safe_filename}"
    return {"url": url, "filename": safe_filename}


# --- Templates (admin) ---

@router.post("/templates", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(data: TemplateCreate, current_user: dict = Depends(get_current_active_admin)):
    """Create a global presentation template (admin only)."""
    try:
        result = await presentation_service.create_template(
            title=data.title,
            slides_data=data.slides_data,
            created_by=current_user["id"],
            group_id=current_user.get("group_id"),
        )
        return result
    except Exception as e:
        logger.error(f"Error creating template: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/templates/{tmpl_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(tmpl_id: str, current_user: dict = Depends(get_current_active_admin)):
    """Delete a template (admin only)."""
    deleted = await presentation_service.delete_template(tmpl_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Шаблон не найден")
