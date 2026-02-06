"""Telegram Bot Worker - Main entry point."""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from aiogram import Dispatcher

from config import settings
from database import Database, create_db_pool
from bot_manager import BotManager
from database_sync import DatabaseSyncService
from middleware.bot_context import BotContextMiddleware
from api.control import router as control_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global instances (for dependencies)
bot_manager: BotManager = None
sync_service: DatabaseSyncService = None
database: Database = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager.

    Handles startup and shutdown logic.
    """
    global bot_manager, sync_service, database

    logger.info("Starting Telegram Bot Worker")

    # Create database pool
    logger.info("Creating database connection pool")
    db_pool = await create_db_pool()

    # Initialize database client
    database = Database(
        pool=db_pool,
        encryption_key=settings.bot_token_encryption_key,
    )

    # Create dispatcher with multibot mode
    dispatcher = Dispatcher()

    # Initialize BotManager
    bot_manager = BotManager(
        dispatcher=dispatcher,
        db_pool=db_pool,
        database=database,
    )

    # Register middleware
    dispatcher.update.middleware(BotContextMiddleware(bot_manager))

    # Inject database into handler context via workflow_data
    dispatcher["database"] = database

    # Initialize DatabaseSyncService
    sync_service = DatabaseSyncService(
        bot_manager=bot_manager,
        database=database,
        sync_interval=settings.database_sync_interval,
    )

    # Start sync service (polling starts automatically when first bot is added)
    await sync_service.start()

    logger.info(
        f"Worker started successfully. "
        f"Active bots: {bot_manager.active_bots_count}, "
        f"Polling bots: {bot_manager.polling_bots_count}"
    )

    yield

    # Shutdown with timeouts to prevent hanging
    logger.info("Shutting down Telegram Bot Worker")
    shutdown_timeout = 5  # seconds per operation

    # Stop sync service
    try:
        await asyncio.wait_for(sync_service.stop(), timeout=shutdown_timeout)
    except asyncio.TimeoutError:
        logger.warning("Sync service stop timed out")

    # Stop polling
    try:
        await asyncio.wait_for(bot_manager.stop_polling(), timeout=shutdown_timeout)
    except asyncio.TimeoutError:
        logger.warning("Bot manager stop timed out")

    # Close database pool
    try:
        await asyncio.wait_for(db_pool.close(), timeout=shutdown_timeout)
    except asyncio.TimeoutError:
        logger.warning("Database pool close timed out")

    logger.info("Worker stopped")


# Create FastAPI app
app = FastAPI(
    title="Telegram Bot Worker",
    description="Multi-bot worker service with aiogram",
    version="1.0.0",
    lifespan=lifespan,
)

# Include control API
app.include_router(control_router)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "Telegram Bot Worker",
        "status": "running",
        "active_bots": bot_manager.active_bots_count if bot_manager else 0,
        "polling_bots": bot_manager.polling_bots_count if bot_manager else 0,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.worker_host,
        port=settings.worker_port,
        log_level="info",
    )
