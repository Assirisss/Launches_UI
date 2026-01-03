"""Grammar and spelling check router."""
import logging
import sys
from pathlib import Path
from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel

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
    """Check grammar and spelling in text using GPT-4o-mini."""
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
2. НЕ изменять стиль, структуру предложений или лексику (только явные ошибки)
3. Сохранить исходное форматирование (абзацы, переносы строк)

Формат ответа:
ИСПРАВЛЕННЫЙ ТЕКСТ:
[здесь полный исправленный текст]

СПИСОК ИЗМЕНЕНИЙ:
1. До - после
2.

Если ошибок НЕТ — напиши: Ошибок не обнаружено."""

        # User prompt with the text to check
        user_prompt = f"Проверь и исправь следующий текст:\n\n{request.text}"

        # Call LLM with gpt-4o-mini model
        response = await llm_service.generate_text(
            prompt=user_prompt,
            system_prompt=system_prompt,
            override_model="gpt-4o-mini",
            temperature=0.3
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

    except Exception as e:
        logger.error(f"Error checking grammar: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to check grammar: {str(e)}"
        )


