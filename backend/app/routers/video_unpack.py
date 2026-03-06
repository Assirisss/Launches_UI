"""Video Unpack router — транскрипция + LLM-выжимка за один шаг."""
import logging
import os
import httpx
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from backend.app.core.dependencies import make_quota_dependency
from backend.app.services.system_prompts_service import get_system_prompt

router = APIRouter(prefix="/video-unpack", tags=["VideoUnpack"])
logger = logging.getLogger(__name__)

OPENROUTER_API_URL = os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1")

# Системные промпты по формату контента
FORMAT_SYSTEM_PROMPTS = {
    "personality": (
        "Ты профессиональный аналитик и биограф. Тебе дана транскрипция разговора/интервью с экспертом.\n"
        "Создай детальную распаковку личности на русском языке:\n"
        "- Кто этот человек: имя, род деятельности, экспертиза\n"
        "- Биография: ключевые этапы жизни и карьеры\n"
        "- Проекты: чем занимается, что создал, достижения\n"
        "- Мысли и убеждения: ключевые идеи, философия, ценности\n"
        "- Уникальность: что отличает от других, сильные стороны\n"
        "- Цитаты: самые яркие и запоминающиеся высказывания\n"
        "Форматируй с заголовками и списками. Пиши живым языком, не сухо."
    ),
    "video": (
        "Ты профессиональный аналитик. Тебе дана транскрипция видео.\n"
        "Создай структурированную выжимку главных идей на русском языке:\n"
        "- Главная тема: о чём видео (2-3 предложения)\n"
        "- Ключевые идеи: основные тезисы и мысли (пронумерованный список)\n"
        "- Практические советы: конкретные рекомендации и шаги (если есть)\n"
        "- Важные факты и примеры\n"
        "- Выводы: итоговое резюме\n"
        "Форматируй с заголовками и списками."
    ),
    "general": (
        "Ты профессиональный аналитик. Тебе дана транскрипция аудио или видео.\n"
        "Самостоятельно определи тип контента (интервью, лекция, подкаст, совещание, "
        "выступление и т.д.) и создай выжимку, подходящую именно для этого типа.\n"
        "В начале укажи: «Тип контента: ...»\n"
        "Далее создай структурированную выжимку на русском языке с:\n"
        "- Краткое резюме (2-3 предложения)\n"
        "- Основные тезисы и идеи\n"
        "- Важные детали, факты, цитаты\n"
        "- Ключевые выводы и рекомендации\n"
        "Форматируй с заголовками и списками."
    ),
}

VALID_FORMATS = set(FORMAT_SYSTEM_PROMPTS.keys())


class ExtractRequest(BaseModel):
    text: str
    format: str = "general"
    filename: str = ""


class ExtractResponse(BaseModel):
    extraction: str


@router.post("/extract", response_model=ExtractResponse)
async def extract_from_transcription(
    request: ExtractRequest,
    current_user: dict = Depends(make_quota_dependency("llm", "video-unpack/extract")),
):
    """
    Принять готовую транскрипцию и вернуть LLM-выжимку через DeepSeek.

    - text: транскрипция (plain text)
    - format: тип контента (personality|video|general)
    - filename: имя исходного файла (для контекста)
    """
    if not request.text.strip():
        raise HTTPException(status_code=422, detail="Текст транскрипции не может быть пустым.")

    if not os.getenv("OPENROUTER_API_KEY", ""):
        raise HTTPException(
            status_code=500,
            detail="API ключ не настроен на сервере. Обратитесь к администратору.",
        )

    content_format = request.format if request.format in VALID_FORMATS else "general"

    # Load prompt from DB with fallback to default
    db_prompts = None
    try:
        db_prompts = await get_system_prompt('video_unpack')
    except Exception:
        pass

    prompt_key = f"{content_format}Prompt"
    if db_prompts and db_prompts.get(prompt_key):
        system_prompt = db_prompts[prompt_key]
    else:
        system_prompt = FORMAT_SYSTEM_PROMPTS[content_format]

    # Ограничиваем размер текста (~100k символов)
    max_chars = 100_000
    text_to_process = request.text[:max_chars]
    if len(request.text) > max_chars:
        logger.warning(
            f"[video-unpack] Transcription truncated from {len(request.text)} to {max_chars} chars"
        )

    file_hint = f" файла «{request.filename}»" if request.filename else ""
    user_prompt = (
        f"Транскрипция{file_hint}:\n\n{text_to_process}"
    )

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{OPENROUTER_API_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {os.getenv("OPENROUTER_API_KEY", "")}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "deepseek/deepseek-chat",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "max_tokens": 4000,
                    "temperature": 0.4,
                },
            )

        if response.status_code != 200:
            logger.error(f"[video-unpack] OpenRouter API error: {response.status_code} - {response.text}")
            raise HTTPException(
                status_code=502,
                detail=f"Ошибка OpenRouter API: {response.status_code}",
            )

        result_data = response.json()
        extraction = result_data["choices"][0]["message"]["content"]

        if not extraction or not extraction.strip():
            raise HTTPException(status_code=502, detail="Пустой ответ от DeepSeek")

        return ExtractResponse(extraction=extraction)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[video-unpack] Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Ошибка при генерации выжимки")
