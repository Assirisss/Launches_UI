"""Transcription router with WebSocket support."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException, Depends
from backend.app.services.transcription_manager import transcription_manager
from backend.app.core.dependencies import get_current_user, make_quota_dependency
import logging
import asyncio

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/transcription", tags=["Transcription"])


@router.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    """
    WebSocket endpoint для отслеживания прогресса транскрибации.

    Поддерживает:
    - Получение real-time обновлений прогресса
    - Отмену операции через команду 'cancel'
    - Автоматическое переподключение
    """
    logger.info(f"[WS] Incoming connection for task {task_id}")
    await websocket.accept()

    # Добавляем WebSocket к задаче
    if not await transcription_manager.add_websocket(task_id, websocket):
        logger.warning(f"[WS] Task {task_id} not found, closing connection")
        await websocket.close(code=1008, reason="Task not found")
        return

    logger.info(f"[WS] WebSocket connected successfully for task {task_id}")

    try:

        # Слушаем команды от клиента
        while True:
            try:
                data = await websocket.receive_json()

                # Обработка команды отмены
                if data.get("action") == "cancel":
                    transcription_manager.cancel_task(task_id)
                    await websocket.send_json({
                        "type": "cancelled",
                        "task_id": task_id,
                        "message": "Task cancelled by user"
                    })
                    logger.info(f"Task {task_id} cancelled by user")
                    break

            except Exception as e:
                logger.error(f"Error processing WebSocket message: {e}")
                break

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for task {task_id}")

    finally:
        await transcription_manager.remove_websocket(task_id, websocket)


@router.post("/start")
async def start_transcription(
    file: UploadFile = File(...),
    current_user: dict = Depends(make_quota_dependency("transcription", "transcription/start"))
):
    """
    Начать транскрибацию файла (аудио или видео).

    Автоопределение типа файла и запуск обработки в фоне.
    Возвращает task_id для подключения к WebSocket.

    Returns:
        {
            "task_id": "uuid",
            "websocket_url": "/api/v1/transcription/ws/{task_id}",
            "filename": "file.mp4",
            "file_size": 52428800
        }
    """
    # Читаем содержимое файла
    logger.info(f"[START] Receiving file: {file.filename} (content_type: {file.content_type})")
    start_time = __import__('time').time()

    content = await file.read()

    read_time = __import__('time').time() - start_time
    file_size_mb = len(content) / (1024 * 1024)
    logger.info(f"[START] File read complete: {file_size_mb:.2f} MB in {read_time:.2f}s")

    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    # Создаем задачу
    task_id = transcription_manager.create_task(
        filename=file.filename,
        file_size=len(content)
    )
    logger.info(f"[START] Created task {task_id} for file {file.filename} ({file_size_mb:.2f} MB)")

    # Запускаем обработку в фоне, передаем user_id
    user_id = current_user["id"]
    # Небольшая задержка перед запуском обработки, чтобы дать время WebSocket подключиться
    asyncio.create_task(process_transcription_task(task_id, content, file.filename, user_id))
    logger.info(f"[START] Background task started for {task_id}")

    return {
        "task_id": task_id,
        "websocket_url": f"/api/v1/transcription/ws/{task_id}",
        "filename": file.filename,
        "file_size": len(content)
    }


@router.get("/status/{task_id}")
async def get_task_status(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Получить текущий статус задачи транскрибации.

    Args:
        task_id: ID задачи
        current_user: Текущий пользователь (из токена)

    Returns:
        Текущий статус задачи или 404 если задача не найдена
    """
    status = transcription_manager.get_task_status(task_id)
    if status is None:
        raise HTTPException(
            status_code=404,
            detail=f"Task {task_id} not found"
        )
    return status


@router.get("/list")
async def list_transcriptions(
    limit: int = 50,
    offset: int = 0,
    current_user: dict = Depends(get_current_user)
):
    """
    Получить список транскрипций текущего пользователя.

    Args:
        limit: Максимальное количество результатов
        offset: Смещение для пагинации
        current_user: Текущий пользователь (из токена)

    Returns:
        Список транскрипций пользователя
    """
    try:
        from backend.app.services.qdrant_service import QdrantService

        qdrant = QdrantService(collection_name="transcriptions")
        user_id = current_user["id"]
        transcriptions = qdrant.get_transcriptions(
            limit=limit,
            offset=offset,
            user_id=user_id
        )

        return {"transcriptions": transcriptions}
    except Exception as e:
        logger.error(f"Error getting transcriptions: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get transcriptions: {str(e)}"
        )


async def process_transcription_task(task_id: str, content: bytes, filename: str, user_id: str):
    """
    Обработка транскрибации в фоновом режиме.

    Этапы:
    1. Определение типа файла (аудио/видео)
    2. Stage 0: Извлечение аудио (для видео)
    3. Stage 1: Разбиение на части (если > 9MB)
    4. Stage 2: Транскрибация частей
    5. Stage 3: Объединение результатов
    6. Автосохранение в Qdrant
    """
    from backend.app.services.transcription_processor import TranscriptionProcessor
    from backend.app.models.transcription import TranscriptionError, TranscriptionStage
    import traceback

    logger.info(f"[TASK {task_id}] Starting transcription task for file {filename} (user: {user_id})")
    logger.info(f"[TASK {task_id}] File size: {len(content) / 1024 / 1024:.2f} MB")

    # Даем время на подключение WebSocket
    await asyncio.sleep(0.5)

    logger.info(f"[TASK {task_id}] Starting processor")

    try:
        processor = TranscriptionProcessor(task_id, content, filename, user_id)
        await processor.process()
        logger.info(f"[TASK {task_id}] Processing completed successfully")
    except Exception as e:
        logger.error(f"[TASK {task_id}] Failed to process: {e}")
        logger.error(traceback.format_exc())

        # Отправляем ошибку через менеджер
        error = TranscriptionError(
            task_id=task_id,
            stage=TranscriptionStage.FAILED,
            progress_percent=0,
            error=str(e),
            error_code="PROCESSING_ERROR"
        )
        await transcription_manager.send_error(task_id, error)
        logger.info(f"[TASK {task_id}] Error sent to client")
