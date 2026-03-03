"""Worker Control API endpoints."""
import logging
from typing import Dict, Any
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, HTTPException, Depends, Header

from bot_manager import BotManager
from config import settings
from database_sync import DatabaseSyncService
from models import (
    AddBotRequest,
    BotStatusResponse,
    WorkerBotsResponse,
    WorkerHealthResponse,
)

# Cipher for decrypting bot tokens received from the backend
_cipher = Fernet(settings.bot_token_encryption_key.encode()) if settings.bot_token_encryption_key else None

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/worker", tags=["Worker Control"])


def get_bot_manager() -> BotManager:
    """Dependency to get BotManager instance."""
    # This will be set in main.py
    from main import bot_manager
    return bot_manager


def get_sync_service() -> DatabaseSyncService:
    """Dependency to get DatabaseSyncService instance."""
    from main import sync_service
    return sync_service


def verify_worker_secret(x_worker_secret: str = Header(...)) -> str:
    """Verify the worker authentication secret.

    Raises:
        HTTPException: If secret is missing or invalid
    """
    if x_worker_secret != settings.worker_auth_secret:
        raise HTTPException(
            status_code=403,
            detail="Invalid or missing worker authentication secret",
        )
    return x_worker_secret


@router.post("/bots/{bot_id}")
async def add_or_update_bot(
    bot_id: str,
    request: AddBotRequest,
    _secret: str = Depends(verify_worker_secret),
    bot_manager: BotManager = Depends(get_bot_manager),
) -> Dict[str, str]:
    """Add or update a bot in the worker.

    Args:
        bot_id: Bot identifier (must match request.bot_id)
        request: Bot configuration
        bot_manager: BotManager instance

    Returns:
        Success response
    """
    if bot_id != request.bot_id:
        raise HTTPException(
            status_code=400,
            detail="bot_id in path must match bot_id in request body",
        )

    logger.info(f"API: Adding/updating bot {bot_id}")

    # Decrypt token — backend sends it encrypted to avoid transmitting plain text over the wire
    if _cipher is None:
        raise HTTPException(status_code=500, detail="Token encryption key not configured")
    try:
        plain_token = _cipher.decrypt(request.encrypted_token.encode()).decode()
    except (InvalidToken, Exception) as e:
        logger.error(f"Failed to decrypt token for bot {bot_id}: {type(e).__name__}")
        raise HTTPException(status_code=400, detail="Invalid encrypted token")

    try:
        await bot_manager.add_bot(
            bot_id=request.bot_id,
            token=plain_token,
            questions=request.questions,
            admin_user_id=request.admin_user_id,
            welcome_message=request.welcome_message,
            completion_message=request.completion_message,
            completion_media=request.completion_media.dict() if request.completion_media else None,
            already_completed_message=request.already_completed_message
        )

        return {
            "status": "success",
            "message": f"Bot {bot_id} added/updated successfully",
        }
    except Exception as e:
        logger.error(f"Failed to add/update bot {bot_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to add/update bot: {str(e)}",
        )


@router.delete("/bots/{bot_id}")
async def remove_bot(
    bot_id: str,
    _secret: str = Depends(verify_worker_secret),
    bot_manager: BotManager = Depends(get_bot_manager),
) -> Dict[str, str]:
    """Remove a bot from the worker.

    Args:
        bot_id: Bot identifier
        bot_manager: BotManager instance

    Returns:
        Success response
    """
    logger.info(f"API: Removing bot {bot_id}")

    try:
        await bot_manager.remove_bot(bot_id)

        return {
            "status": "success",
            "message": f"Bot {bot_id} removed successfully",
        }
    except Exception as e:
        logger.error(f"Failed to remove bot {bot_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to remove bot: {str(e)}",
        )


@router.get("/bots", response_model=WorkerBotsResponse)
async def list_bots(
    _secret: str = Depends(verify_worker_secret),
    bot_manager: BotManager = Depends(get_bot_manager),
) -> WorkerBotsResponse:
    """List all active bots in the worker.

    Args:
        bot_manager: BotManager instance

    Returns:
        List of active bots
    """
    active_bots = bot_manager.list_active_bots()

    return WorkerBotsResponse(
        bots=[
            BotStatusResponse(
                bot_id=bot["bot_id"],
                active=bot["active"],
                polling=bot.get("polling", True),
                questions_count=bot["questions_count"],
            )
            for bot in active_bots
        ],
        count=len(active_bots),
    )


@router.post("/bots/reload")
async def force_reload(
    _secret: str = Depends(verify_worker_secret),
    sync_service: DatabaseSyncService = Depends(get_sync_service),
) -> Dict[str, Any]:
    """Force reload bots from database.

    Args:
        sync_service: DatabaseSyncService instance

    Returns:
        Sync statistics
    """
    logger.info("API: Force reload requested")

    try:
        stats = await sync_service.force_sync()

        return {
            "status": "success",
            "message": "Bots reloaded from database",
            "stats": stats,
        }
    except Exception as e:
        logger.error(f"Failed to reload bots: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to reload bots: {str(e)}",
        )


@router.get("/health", response_model=WorkerHealthResponse)
async def health_check(
    bot_manager: BotManager = Depends(get_bot_manager),
) -> WorkerHealthResponse:
    """Health check endpoint with database connectivity check.

    No authentication required — used by Docker healthcheck.

    Args:
        bot_manager: BotManager instance

    Returns:
        Health status including database connection
    """
    db_connected = True
    error_msg = None

    # Check database connection
    try:
        async with bot_manager.database.pool.acquire(timeout=5) as conn:
            await conn.fetchval("SELECT 1")
    except Exception as e:
        db_connected = False
        logger.warning(f"Health check: Database connection failed: {e}")
        error_msg = "Database connection failed"

    # Determine overall health status
    polling_healthy = bot_manager.polling_healthy
    polling_failed_at = bot_manager.polling_failed_at

    if not db_connected:
        status = "unhealthy"
    elif not polling_healthy and bot_manager.active_bots_count > 0:
        status = "degraded"
        if not error_msg:
            error_msg = "Polling failed, recovery in progress"
    else:
        status = "healthy"

    return WorkerHealthResponse(
        status=status,
        active_bots=bot_manager.active_bots_count,
        polling_bots=bot_manager.polling_bots_count,
        polling=bot_manager.is_polling,
        polling_healthy=polling_healthy,
        polling_failed_at=polling_failed_at.isoformat() if polling_failed_at else None,
        db_connected=db_connected,
        error=error_msg,
    )
