"""Grammar and spelling check router."""
import logging
import sys
from pathlib import Path
from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel
import httpx

from backend.app.core.dependencies import get_current_user

router = APIRouter(tags=["Grammar"])

logger = logging.getLogger(__name__)

# Try to import LLMService - if it fails, the grammar check endpoint will be disabled
try:
    from backend.app.services.llm_service import LLMService, get_user_api_key
    LLM_SERVICE_AVAILABLE = True
    logger.info("LLMService module loaded successfully for grammar check")
except ImportError as e:
    logger.warning(f"LLMService not available: {e}. Grammar check endpoint will be disabled.")
    LLM_SERVICE_AVAILABLE = False
    LLMService = None
    get_user_api_key = None


class GrammarCheckRequest(BaseModel):
    text: str


class GrammarCheckResponse(BaseModel):
    corrected_text: str
    changes: list[str]
    has_errors: bool


@router.post("/grammar/check", response_model=GrammarCheckResponse)
async def check_grammar(request: GrammarCheckRequest, current_user: dict = Depends(get_current_user)):
    """Check grammar and spelling in text using YandexGPT-5.1-Pro."""
    if not LLM_SERVICE_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLMService is not available. Please configure POLZA_AI_API_KEY."
        )

    if not request.text or not request.text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Text is required"
        )

    try:
        # Check if user has API key configured
        user_api_key = await get_user_api_key(current_user["id"])
        if not user_api_key:
            raise HTTPException(
                status_code=403,
                detail="API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ."
            )

        # Initialize LLMService
        llm_service = LLMService()
        llm_service.set_api_key(user_api_key)  # Use user's API key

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

        # Call LLM with YandexGPT-5.1-Pro model
        # Try YandexGPT first, fallback to gpt-4o-mini if it fails
        model_name = "yandex/yandexgpt-5-1-pro"
        response = None
        last_error = None
        
        try:
            logger.info(f"Calling LLM with model: {model_name}, temperature: 0.2")
            logger.info(f"User prompt length: {len(user_prompt)} chars, System prompt length: {len(system_prompt)} chars")
            response = await llm_service.generate_text(
                prompt=user_prompt,
                system_prompt=system_prompt,
                override_model=model_name,
                temperature=0.2
            )
            logger.info(f"LLM response received, length: {len(response) if response else 0}")
        except Exception as e:
            last_error = e
            logger.warning(f"Failed to use model {model_name}: {type(e).__name__}: {e}", exc_info=True)
            # Try fallback to gpt-4o-mini
            logger.info("Trying fallback model: openai/gpt-4o-mini")
            try:
                response = await llm_service.generate_text(
                    prompt=user_prompt,
                    system_prompt=system_prompt,
                    override_model="openai/gpt-4o-mini",
                    temperature=0.2
                )
                logger.info(f"Fallback model succeeded, response length: {len(response) if response else 0}")
            except Exception as fallback_error:
                logger.error(f"Fallback model also failed: {type(fallback_error).__name__}: {fallback_error}", exc_info=True)
                # Get detailed error message
                error_detail = str(fallback_error)
                if isinstance(fallback_error, httpx.HTTPStatusError):
                    try:
                        error_data = fallback_error.response.json()
                        error_detail = error_data.get("error", {}).get("message", str(fallback_error.response.text))
                    except:
                        error_detail = str(fallback_error.response.text)
                elif isinstance(last_error, httpx.HTTPStatusError):
                    try:
                        error_data = last_error.response.json()
                        error_detail = error_data.get("error", {}).get("message", str(last_error.response.text))
                    except:
                        error_detail = str(last_error.response.text)
                
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Ошибка API модели: {error_detail}. Проверьте, что модель доступна в вашем API ключе."
                )

        # Check if we got a response
        if response is None:
            logger.error("LLM service returned None response")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Модель не вернула ответ. Попробуйте еще раз или используйте другую модель."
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


