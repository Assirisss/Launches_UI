"""Extract router - структуризация текстовых файлов с WebSocket прогрессом."""
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Form, WebSocket, WebSocketDisconnect
from backend.app.core.dependencies import get_current_user, make_quota_dependency
from backend.app.services.system_prompts_service import get_system_prompt
from backend.app.services.extract_manager import extract_manager
from backend.app.services.document_parser import document_parser
from backend.app.models.extract import (
    ExtractStage,
    ProgressUpdate,
    ExtractResult,
    ExtractError
)
from enum import Enum
import logging
import os
import httpx
import asyncio

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/extract", tags=["Extract"])

# OpenRouter API configuration
OPENROUTER_API_URL = os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1")


class ExtractType(str, Enum):
    """Тематики для выжимки."""
    EXPERT = "expert"  # Эксперт
    VIDEO = "video"  # Видео
    PODCAST = "podcast"  # Подкаст
    INTERVIEW = "interview"  # Интервью
    WEBINAR = "webinar"  # Вебинар
    GENERAL = "general"  # Общая тема


# Простые промпты для выжимки
EXTRACT_PROMPTS = {
    ExtractType.EXPERT: """Сделай выжимку из этой транскрибации разговора с экспертом. Выдели главное о его опыте, проектах и идеях.

Текст:
{content}

Напиши краткую выжимку - основные мысли, факты и идеи из разговора.""",

    ExtractType.VIDEO: """Сделай выжимку из этой транскрибации видео. Выдели основную тему и главные моменты.

Текст:
{content}

Напиши краткую выжимку - о чем видео и какие ключевые идеи.""",

    ExtractType.PODCAST: """Сделай выжимку из этой транскрибации подкаста. Выдели главные темы и обсуждаемые вопросы.

Текст:
{content}

Напиши краткую выжимку - основные темы и идеи из подкаста.""",

    ExtractType.INTERVIEW: """Сделай выжимку из этой транскрибации интервью. Выдели главные вопросы и ответы.

Текст:
{content}

Напиши краткую выжимку - основные вопросы и ключевые мысли из интервью.""",

    ExtractType.WEBINAR: """Сделай выжимку из этой транскрибации вебинара. Выдели главные темы и практические советы.

Текст:
{content}

Напиши краткую выжимку - основные темы и полезные идеи из вебинара.""",

    ExtractType.GENERAL: """Сделай выжимку из этого текста. Выдели главные мысли и ключевую информацию.

Текст:
{content}

Напиши краткую выжимку - основные идеи и важные моменты."""
}


@router.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    """
    WebSocket endpoint для отслеживания прогресса обработки.
    """
    logger.info(f"[WS] Incoming connection for extract task {task_id}")
    await websocket.accept()

    # Добавляем WebSocket к задаче
    if not await extract_manager.add_websocket(task_id, websocket):
        logger.warning(f"[WS] Extract task {task_id} not found, closing connection")
        await websocket.close(code=1008, reason="Task not found")
        return

    logger.info(f"[WS] WebSocket connected successfully for extract task {task_id}")

    try:
        # Слушаем команды от клиента
        while True:
            try:
                data = await websocket.receive_json()

                # Обработка команды отмены
                if data.get("action") == "cancel":
                    extract_manager.cancel_task(task_id)
                    await websocket.send_json({
                        "type": "cancelled",
                        "task_id": task_id,
                        "message": "Task cancelled by user"
                    })
                    logger.info(f"Extract task {task_id} cancelled by user")
                    break

            except Exception as e:
                logger.error(f"Error processing WebSocket message: {e}")
                break

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for extract task {task_id}")

    finally:
        await extract_manager.remove_websocket(task_id, websocket)


@router.post("/start")
async def start_extract(
    file: UploadFile = File(...),
    extract_type: ExtractType = Form(...),
    current_user: dict = Depends(make_quota_dependency("llm", "extract/start"))
):
    """
    Начать обработку файла для выжимки.

    Returns:
        {
            "task_id": "uuid",
            "websocket_url": "/api/v1/extract/ws/{task_id}",
            "filename": "file.txt",
            "file_size": 12345
        }
    """
    try:
        user_id = current_user.get("id")
        logger.info(f"Extract request from user {user_id}: type={extract_type}, file={file.filename}")

        # Проверка типа файла
        allowed_extensions = {'.txt', '.pdf', '.docx', '.doc', '.rtf'}
        file_ext = None
        if file.filename:
            file_ext = '.' + file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else None

        if not file_ext or file_ext not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"Неподдерживаемый формат файла. Поддерживаются: {', '.join(allowed_extensions)}"
            )

        # Читаем содержимое файла
        content_bytes = await file.read()

        if not content_bytes:
            raise HTTPException(status_code=400, detail="Empty file")

        # Создаем задачу
        task_id = extract_manager.create_task(
            filename=file.filename,
            file_size=len(content_bytes),
            extract_type=extract_type.value
        )
        logger.info(f"[START] Created extract task {task_id} for file {file.filename}")

        # Запускаем обработку в фоне
        asyncio.create_task(process_extract_task(
            task_id, content_bytes, file.filename, extract_type, user_id
        ))
        logger.info(f"[START] Background task started for {task_id}")

        return {
            "task_id": task_id,
            "websocket_url": f"/api/v1/extract/ws/{task_id}",
            "filename": file.filename,
            "file_size": len(content_bytes)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting extract: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Ошибка запуска обработки"
        )


@router.get("/status/{task_id}")
async def get_task_status(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Получить текущий статус задачи обработки.
    """
    status = extract_manager.get_task_status(task_id)
    if status is None:
        raise HTTPException(
            status_code=404,
            detail=f"Task {task_id} not found"
        )
    return status


async def process_extract_task(
    task_id: str,
    content_bytes: bytes,
    filename: str,
    extract_type: ExtractType,
    user_id: str
):
    """
    Обработка выжимки в фоновом режиме с отправкой прогресса.
    """
    import traceback

    logger.info(f"[TASK {task_id}] Starting extract processing (user: {user_id})")

    # Даем время на подключение WebSocket
    await asyncio.sleep(0.5)

    try:
        # Этап 1: Чтение файла (10%)
        file_ext = filename.rsplit('.', 1)[-1].upper() if '.' in filename else 'файл'
        await extract_manager.send_progress(task_id, ProgressUpdate(
            task_id=task_id,
            stage=ExtractStage.READING_FILE,
            progress_percent=10,
            message=f"Читаем {file_ext} файл..."
        ))

        # Извлекаем текст используя document_parser
        try:
            content, file_format = await document_parser.extract_text(content_bytes, filename)
            logger.info(f"[TASK {task_id}] Extracted text from {file_format}: {len(content)} chars")
            
            # Обновляем прогресс после успешного извлечения
            await extract_manager.send_progress(task_id, ProgressUpdate(
                task_id=task_id,
                stage=ExtractStage.READING_FILE,
                progress_percent=20,
                message=f"Извлечено {len(content):,} символов из {file_format.upper()}"
            ))
        except ValueError as e:
            raise ValueError(f"Ошибка при чтении файла: {str(e)}")

        # Проверка размера контента
        if len(content) < 100:
            raise ValueError("Файл слишком короткий. Минимум 100 символов.")

        if len(content) > 500000:  # ~500KB текста
            raise ValueError("Файл слишком большой. Максимум 500KB текста.")

        logger.info(f"[TASK {task_id}] File read successfully: {len(content)} chars")

        # Этап 2: Обработка через LLM (30%)
        await extract_manager.send_progress(task_id, ProgressUpdate(
            task_id=task_id,
            stage=ExtractStage.PROCESSING,
            progress_percent=30,
            message="Обрабатываем текст через OpenRouter..."
        ))

        # Load prompts from DB with fallback to defaults
        db_prompts = None
        try:
            db_prompts = await get_system_prompt('extract')
        except Exception:
            pass

        # System prompt
        default_system_prompt = "Ты профессиональный аналитик. Создавай краткие и понятные выжимки на русском языке."
        system_prompt_text = (db_prompts.get("systemPrompt") if db_prompts else None) or default_system_prompt

        # User prompt template
        type_key = f"{extract_type.value}Prompt"
        prompt_template = (db_prompts.get(type_key) if db_prompts else None) or EXTRACT_PROMPTS.get(extract_type)
        if not prompt_template:
            raise ValueError(f"Неизвестный тип контента: {extract_type}")

        final_prompt = prompt_template.format(content=content)

        # Проверяем API ключ
        if not os.getenv("OPENROUTER_API_KEY", ""):
            raise ValueError("OpenRouter API ключ не настроен на сервере.")

        # Прогресс 50%
        await extract_manager.send_progress(task_id, ProgressUpdate(
            task_id=task_id,
            stage=ExtractStage.PROCESSING,
            progress_percent=50,
            message="Генерируем выжимку..."
        ))

        # Отправляем на OpenRouter API
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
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
                            "content": system_prompt_text
                        },
                        {
                            "role": "user",
                            "content": final_prompt
                        }
                    ],
                    "max_tokens": 4000,
                    "temperature": 0.7
                }
            )

            if response.status_code != 200:
                logger.error(f"OpenRouter API error: {response.status_code} - {response.text}")
                raise ValueError(f"Ошибка OpenRouter API: {response.status_code}")

            result_data = response.json()
            result = result_data["choices"][0]["message"]["content"]

        if not result or not result.strip():
            raise ValueError("Пустой ответ от OpenRouter")

        logger.info(f"[TASK {task_id}] Processing completed: {len(result)} chars output")

        # Прогресс 90%
        await extract_manager.send_progress(task_id, ProgressUpdate(
            task_id=task_id,
            stage=ExtractStage.PROCESSING,
            progress_percent=90,
            message="Завершаем обработку..."
        ))

        # Отправляем результат (100%)
        await extract_manager.send_result(task_id, ExtractResult(
            task_id=task_id,
            stage=ExtractStage.COMPLETED,
            progress_percent=100,
            result=result,
            original_filename=filename,
            extract_type=extract_type.value,
            success=True
        ))

        logger.info(f"[TASK {task_id}] Result sent to client")

    except ValueError as e:
        # ValueError is used for user-facing validation errors (file too short, etc.)
        logger.warning(f"[TASK {task_id}] Validation error: {e}")
        error = ExtractError(
            task_id=task_id,
            stage=ExtractStage.FAILED,
            progress_percent=0,
            error=str(e),
            error_code="VALIDATION_ERROR"
        )
        await extract_manager.send_error(task_id, error)
        logger.info(f"[TASK {task_id}] Validation error sent to client")
    except Exception as e:
        logger.error(f"[TASK {task_id}] Failed to process: {e}", exc_info=True)

        # Отправляем ошибку
        error = ExtractError(
            task_id=task_id,
            stage=ExtractStage.FAILED,
            progress_percent=0,
            error="Внутренняя ошибка обработки",
            error_code="PROCESSING_ERROR"
        )
        await extract_manager.send_error(task_id, error)
        logger.info(f"[TASK {task_id}] Error sent to client")
