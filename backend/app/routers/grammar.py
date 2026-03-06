"""Grammar and spelling check router."""
import logging
import os
import sys
from pathlib import Path
from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel
import httpx

from backend.app.core.dependencies import get_current_user

router = APIRouter(tags=["Grammar"])

logger = logging.getLogger(__name__)

# OpenRouter API configuration
OPENROUTER_API_URL = os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1")


class GrammarCheckRequest(BaseModel):
    text: str


class GrammarCheckResponse(BaseModel):
    corrected_text: str
    changes: list[str]
    has_errors: bool


@router.post("/grammar/check", response_model=GrammarCheckResponse)
async def check_grammar(request: GrammarCheckRequest, current_user: dict = Depends(get_current_user)):
    """Check grammar and spelling in text using OpenRouter API."""
    if not os.getenv("OPENROUTER_API_KEY", ""):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API ключ не настроен. Пожалуйста, настройте OPENROUTER_API_KEY в переменных окружения."
        )

    if not request.text or not request.text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Text is required"
        )

    try:

        # System prompt for grammar checking
        system_prompt = """Ты — редактор текстов, специализирующийся на проверке орфографии и грамматики русского языка.

Твоя задача:
1. Исправить ВСЕ орфографические и грамматические ошибки в тексте
2. НЕ изменять стиль, структуру предложений или лексику, если это не требуется для устранения ошибки. Не добавляй и не убирай предложения.
3. Сохранить исходное форматирование (абзацы, переносы строк, списки).

Формат ответа (строго соблюдай структуру):

ИСПРАВЛЕННЫЙ ТЕКСТ:
[здесь полный исправленный текст без комментариев]

СПИСОК ИЗМЕНЕНИЙ:
1. [Ошибка] → [Исправление]. 
2. [Ошибка] → [Исправление].

Если ошибок НЕТ — напиши: Ошибок не обнаружено."""

        # Validate text is not empty
        text_to_check = request.text.strip()
        if not text_to_check:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Text is empty or contains only whitespace"
            )
        
        logger.info(f"Grammar check: text length: {len(text_to_check)} chars")
        
        # User prompt with the text to check
        user_prompt = f"Проверь и исправь следующий текст:\n\n{text_to_check}"

        # Call OpenRouter API
        logger.info(f"Calling OpenRouter API for grammar check, temperature: 0.2")
        logger.info(f"User prompt length: {len(user_prompt)} chars, System prompt length: {len(system_prompt)} chars")

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                api_response = await client.post(
                    f"{OPENROUTER_API_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {os.getenv("OPENROUTER_API_KEY", "")}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "deepseek/deepseek-chat",
                        "messages": [
                            {
                                "role": "system",
                                "content": system_prompt
                            },
                            {
                                "role": "user",
                                "content": user_prompt
                            }
                        ],
                        "max_tokens": 4000,
                        "temperature": 0.2
                    }
                )

                if api_response.status_code != 200:
                    logger.error(f"OpenRouter API error: {api_response.status_code} - {api_response.text}")
                    error_detail = "Unknown error"
                    try:
                        error_data = api_response.json()
                        error_detail = error_data.get("error", {}).get("message", "unknown")
                    except Exception:
                        error_detail = "unknown"
                    logger.error(f"OpenRouter API returned {api_response.status_code}: {error_detail}")

                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Ошибка OpenRouter API"
                    )

                result_data = api_response.json()
                response = result_data["choices"][0]["message"]["content"]

                if not response or not response.strip():
                    logger.error("OpenRouter API returned empty response")
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Пустой ответ от OpenRouter API"
                    )

                logger.info(f"OpenRouter API response received, length: {len(response)}")

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error calling OpenRouter API: {type(e).__name__}: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Ошибка при вызове OpenRouter API"
            )

        # Parse response
        corrected_text = ""
        changes = []
        has_errors = True

        # Check if no errors found
        if "Ошибок не обнаружено" in response or "ошибок не обнаружено" in response.lower():
            corrected_text = request.text
            has_errors = False
        else:
            # Extract corrected text
            if "ИСПРАВЛЕННЫЙ ТЕКСТ:" in response:
                parts = response.split("ИСПРАВЛЕННЫЙ ТЕКСТ:", 1)
                if len(parts) > 1:
                    corrected_section = parts[1]
                    if "СПИСОК ИЗМЕНЕНИЙ:" in corrected_section:
                        corrected_text = corrected_section.split("СПИСОК ИЗМЕНЕНИЙ:")[0].strip()
                    else:
                        corrected_text = corrected_section.strip()
            else:
                # If format is different, try to extract text
                corrected_text = response.strip()

            # Extract changes list
            if "СПИСОК ИЗМЕНЕНИЙ:" in response:
                changes_section = response.split("СПИСОК ИЗМЕНЕНИЙ:", 1)[1].strip()
                # Parse numbered list
                for line in changes_section.split('\n'):
                    line = line.strip()
                    if line and (line[0].isdigit() or line.startswith('-')):
                        # Remove leading number and dash
                        clean_line = line.lstrip('0123456789.-) ').strip()
                        if clean_line:
                            changes.append(clean_line)

        return GrammarCheckResponse(
            corrected_text=corrected_text or request.text,
            changes=changes,
            has_errors=has_errors
        )

    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logger.error(f"Error checking grammar: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка при проверке грамматики"
        )


