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

# DeepSeek API configuration
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = os.getenv("DEEPSEEK_API_URL", "https://api.deepseek.com")


class GrammarCheckRequest(BaseModel):
    text: str


class GrammarCheckResponse(BaseModel):
    corrected_text: str
    changes: list[str]
    has_errors: bool


@router.post("/grammar/check", response_model=GrammarCheckResponse)
async def check_grammar(request: GrammarCheckRequest, current_user: dict = Depends(get_current_user)):
    """Check grammar and spelling in text using DeepSeek API."""
    if not DEEPSEEK_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DeepSeek API ключ не настроен. Пожалуйста, настройте DEEPSEEK_API_KEY в переменных окружения."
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

        # Call DeepSeek API
        logger.info(f"Calling DeepSeek API for grammar check, temperature: 0.2")
        logger.info(f"User prompt length: {len(user_prompt)} chars, System prompt length: {len(system_prompt)} chars")
        
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                api_response = await client.post(
                    f"{DEEPSEEK_API_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "deepseek-chat",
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
                    logger.error(f"DeepSeek API error: {api_response.status_code} - {api_response.text}")
                    error_detail = "Unknown error"
                    try:
                        error_data = api_response.json()
                        error_detail = error_data.get("error", {}).get("message", str(api_response.text))
                    except:
                        error_detail = str(api_response.text)
                    
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Ошибка DeepSeek API ({api_response.status_code}): {error_detail}"
                    )

                result_data = api_response.json()
                response = result_data["choices"][0]["message"]["content"]

                if not response or not response.strip():
                    logger.error("DeepSeek API returned empty response")
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Пустой ответ от DeepSeek API"
                    )

                logger.info(f"DeepSeek API response received, length: {len(response)}")

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error calling DeepSeek API: {type(e).__name__}: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Ошибка при вызове DeepSeek API: {str(e)}"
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
        # Log full error details
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Error checking grammar: {e}\n{error_trace}")
        
        # Provide more detailed error message
        error_message = str(e)
        if "API" in error_message or "model" in error_message.lower():
            detail = f"Ошибка API модели: {error_message}"
        else:
            detail = f"Ошибка при проверке грамматики: {error_message}"
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail
        )


