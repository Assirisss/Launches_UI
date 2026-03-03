"""Bot Manager for dynamic multi-bot management.

aiogram 3 requires a single start_polling(*bots) call - one polling loop for all bots.
Adding/removing bots triggers a restart of the polling loop with the updated bot list.
"""
import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
import asyncpg

from database import Database

logger = logging.getLogger(__name__)

RECOVERY_INTERVAL = 300  # 5 minutes between recovery attempts


class BotManager:
    """Manages multiple bot instances with a single shared polling loop."""

    def __init__(self, dispatcher: Dispatcher, db_pool: asyncpg.Pool, database: Database):
        """Initialize BotManager.

        Args:
            dispatcher: aiogram Dispatcher (multibot mode)
            db_pool: Database connection pool
            database: Database client
        """
        self.dispatcher = dispatcher
        self.db_pool = db_pool
        self.database = database

        # In-memory state
        self.bots: Dict[str, Bot] = {}
        self.bot_configs: Dict[str, Dict[str, Any]] = {}
        self.bot_routers: Dict[str, Router] = {}

        # Thread-safety
        self._lock = asyncio.Lock()

        # Single polling task for all bots (aiogram expects one loop)
        self._polling_task: Optional[asyncio.Task] = None
        self._is_polling = False

        # Recovery state
        self._polling_failed_at: Optional[datetime] = None
        self._recovery_task: Optional[asyncio.Task] = None

        # Version counter to prevent race conditions during restarts
        self._polling_version = 0

    async def add_bot(
        self,
        bot_id: str,
        token: str,
        questions: List[Dict[str, Any]],
        admin_user_id: str,
        welcome_message: str = "Добро пожаловать! 👋",
        completion_message: str = "Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены.",
        completion_media: Optional[Dict[str, Any]] = None,
        already_completed_message: str = "Вы уже прошли опрос. Спасибо за участие! ✅"
    ) -> None:
        """Add a new bot to the manager.

        Args:
            bot_id: Unique bot identifier
            token: Telegram bot token
            questions: List of questions for the bot
            admin_user_id: Admin user ID who owns this bot
            welcome_message: Welcome message before first question
            completion_message: Message shown after completing survey
            completion_media: Optional media data for completion message
            already_completed_message: Message shown if user already completed
        """
        async with self._lock:
            if bot_id in self.bots:
                logger.info(f"Bot {bot_id} already exists, updating config")
                await self._update_bot_config_internal(bot_id, questions)
                return

            logger.info(f"Adding bot {bot_id}")

            # Create Bot instance
            bot = Bot(
                token=token,
                default=DefaultBotProperties(parse_mode=ParseMode.HTML),
            )

            # Create router for this bot
            router = Router()

            # Register handlers (imported here to avoid circular imports)
            from aiogram.filters import Command
            from aiogram import F
            from handlers.start_handler import cmd_start
            from handlers.callback_handler import handle_answer

            router.message.register(cmd_start, Command("start"))
            router.callback_query.register(
                handle_answer,
                F.data.startswith("answer:"),
            )

            # Include router in dispatcher
            self.dispatcher.include_router(router)

            # Store state — do NOT store plain-text token; Bot object holds it internally
            self.bots[bot_id] = bot
            self.bot_configs[bot_id] = {
                "questions": questions,
                "admin_user_id": admin_user_id,
                "welcome_message": welcome_message,
                "completion_message": completion_message,
                "completion_media": completion_media,
                "already_completed_message": already_completed_message
            }
            self.bot_routers[bot_id] = router

            logger.info(f"Bot {bot_id} added successfully")

            # aiogram 3 requires ONE polling loop for all bots - restart to include new bot
            if not self._is_polling:
                logger.info("Starting polling for new bot")
                asyncio.create_task(self._delayed_start_polling())
            else:
                logger.info("Restarting polling to include new bot")
                asyncio.create_task(self._restart_polling())

    async def remove_bot(self, bot_id: str) -> None:
        """Remove a bot from the manager.

        Args:
            bot_id: Bot identifier to remove
        """
        async with self._lock:
            if bot_id not in self.bots:
                logger.warning(f"Bot {bot_id} not found, skipping removal")
                return

            logger.info(f"Removing bot {bot_id}")

            # Close bot session before removing (will restart polling with remaining bots)
            bot = self.bots[bot_id]
            try:
                await bot.session.close()
            except Exception as e:
                logger.warning(f"Error closing session for bot {bot_id}: {e}")

            # Remove from state
            del self.bots[bot_id]
            del self.bot_configs[bot_id]
            del self.bot_routers[bot_id]

            logger.info(f"Bot {bot_id} removed successfully")

            # Restart polling with remaining bots (or stop if none left)
            if self._is_polling:
                asyncio.create_task(self._restart_polling())

    async def update_bot_config(
        self,
        bot_id: str,
        questions: List[Dict[str, Any]],
        welcome_message: Optional[str] = None,
        completion_message: Optional[str] = None,
        completion_media: Optional[Dict[str, Any]] = None,
        already_completed_message: Optional[str] = None,
    ) -> None:
        """Update bot configuration (hot reload without restart).

        Args:
            bot_id: Bot identifier
            questions: New list of questions
            welcome_message: Welcome message (optional)
            completion_message: Completion message (optional)
            completion_media: Completion media data (optional)
            already_completed_message: Already completed message (optional)
        """
        async with self._lock:
            await self._update_bot_config_internal(
                bot_id, questions, welcome_message,
                completion_message, completion_media, already_completed_message
            )

    async def _update_bot_config_internal(
        self,
        bot_id: str,
        questions: List[Dict[str, Any]],
        welcome_message: Optional[str] = None,
        completion_message: Optional[str] = None,
        completion_media: Optional[Dict[str, Any]] = None,
        already_completed_message: Optional[str] = None,
    ) -> None:
        """Internal method to update bot config (must be called with lock held).

        Args:
            bot_id: Bot identifier
            questions: New list of questions
            welcome_message: Welcome message (optional)
            completion_message: Completion message (optional)
            completion_media: Completion media data (optional)
            already_completed_message: Already completed message (optional)
        """
        if bot_id not in self.bot_configs:
            logger.warning(f"Bot {bot_id} not found, skipping config update")
            return

        logger.info(f"Updating config for bot {bot_id}")
        self.bot_configs[bot_id]["questions"] = questions

        # Update messages if provided
        if welcome_message is not None:
            self.bot_configs[bot_id]["welcome_message"] = welcome_message
        if completion_message is not None:
            self.bot_configs[bot_id]["completion_message"] = completion_message
        if completion_media is not None:
            self.bot_configs[bot_id]["completion_media"] = completion_media
        if already_completed_message is not None:
            self.bot_configs[bot_id]["already_completed_message"] = already_completed_message

        logger.info(
            f"Config updated for bot {bot_id}, questions: {len(questions)}, "
            f"has_media: {completion_media is not None}"
        )

    def get_bot_config(self, bot_id: str) -> Optional[Dict[str, Any]]:
        """Get bot configuration.

        Args:
            bot_id: Bot identifier

        Returns:
            Bot configuration or None if not found
        """
        return self.bot_configs.get(bot_id)

    def get_bot_by_instance(self, bot: Bot) -> Optional[str]:
        """Get bot_id by Bot instance.

        Args:
            bot: Bot instance

        Returns:
            bot_id or None if not found
        """
        for bot_id, bot_instance in self.bots.items():
            if bot_instance == bot:
                return bot_id
        return None

    def list_active_bots(self) -> List[Dict[str, Any]]:
        """List all active bots.

        Returns:
            List of bot info dictionaries
        """
        return [
            {
                "bot_id": bot_id,
                "active": True,
                "polling": self._is_polling,
                "questions_count": len(config["questions"]),
            }
            for bot_id, config in self.bot_configs.items()
        ]

    async def _delayed_start_polling(self) -> None:
        """Start polling after a short delay (to release lock)."""
        self._polling_version += 1
        my_version = self._polling_version
        await asyncio.sleep(0.1)
        if self._polling_version != my_version:
            logger.info(f"Skipping delayed start (version {my_version} superseded by {self._polling_version})")
            return
        await self.start_polling()

    async def _restart_polling(self) -> None:
        """Restart polling to reflect bot list changes."""
        self._polling_version += 1
        my_version = self._polling_version
        await asyncio.sleep(0.1)  # Release lock first

        if self._polling_version != my_version:
            logger.info(f"Skipping restart (version {my_version} superseded by {self._polling_version})")
            return

        logger.info("Restarting polling...")

        # Stop current polling
        if self._polling_task:
            self._polling_task.cancel()
            try:
                await self._polling_task
            except asyncio.CancelledError:
                pass

        self._is_polling = False

        # Small delay to ensure clean shutdown
        await asyncio.sleep(0.5)

        if self._polling_version != my_version:
            logger.info(f"Skipping restart after shutdown (version {my_version} superseded)")
            return

        # Start polling with updated bot list (or do nothing if no bots)
        await self.start_polling()

    async def start_polling(self) -> None:
        """Start polling for all registered bots (single loop, aiogram 3 requirement)."""
        if self._is_polling:
            logger.warning("Polling already started")
            return

        if not self.bots:
            logger.info("No bots to poll, skipping polling start")
            return

        logger.info(f"Starting polling for {len(self.bots)} bot(s)")
        self._is_polling = True
        self._polling_failed_at = None  # Clear failure state

        # Single polling loop for ALL bots - aiogram 3 design
        self._polling_task = asyncio.create_task(self._polling_loop())
        logger.info("Polling started")

    async def _polling_loop(self) -> None:
        """Single polling loop for all bots with auto-retry on failure."""
        max_retries = 5
        retry_count = 0
        base_delay = 5  # seconds

        while self._is_polling and retry_count < max_retries:
            try:
                logger.info(f"Starting polling loop (attempt {retry_count + 1}/{max_retries})")
                # Clear recovery state on successful start
                self._polling_failed_at = None
                await self.dispatcher.start_polling(
                    *self.bots.values(),
                    allowed_updates=["message", "callback_query"],
                )
                # If polling exits normally (shouldn't happen), reset retry count
                retry_count = 0
            except asyncio.CancelledError:
                logger.info("Polling cancelled")
                break
            except Exception as e:
                retry_count += 1
                delay = min(base_delay * (2 ** (retry_count - 1)), 60)  # Max 60s
                logger.error(
                    f"Polling error (attempt {retry_count}/{max_retries}): {e}. "
                    f"Retrying in {delay}s...",
                    exc_info=True
                )
                if retry_count < max_retries:
                    await asyncio.sleep(delay)
                else:
                    logger.critical(
                        f"Polling failed after {max_retries} attempts. "
                        "Starting recovery loop..."
                    )
                    self._is_polling = False
                    self._polling_failed_at = datetime.utcnow()
                    # Launch recovery loop instead of giving up forever
                    self._recovery_task = asyncio.create_task(self._recovery_loop())

    async def _recovery_loop(self) -> None:
        """Periodically attempt to restart polling after total failure."""
        logger.info(f"Recovery loop started, will retry every {RECOVERY_INTERVAL}s")
        while self._polling_failed_at is not None:
            await asyncio.sleep(RECOVERY_INTERVAL)
            if self._polling_failed_at is None:
                # Already recovered (e.g. manual restart via API)
                break
            logger.info("Recovery: attempting to restart polling...")
            try:
                await self.start_polling()
                if self._is_polling:
                    logger.info("Recovery: polling restarted successfully!")
                    self._polling_failed_at = None
                    break
            except Exception as e:
                logger.error(f"Recovery: restart failed: {e}", exc_info=True)
        logger.info("Recovery loop ended")

    async def stop_polling(self) -> None:
        """Stop polling."""
        logger.info("Stopping polling")
        self._is_polling = False
        self._polling_failed_at = None

        # Cancel recovery loop if running
        if self._recovery_task and not self._recovery_task.done():
            self._recovery_task.cancel()
            try:
                await self._recovery_task
            except asyncio.CancelledError:
                pass
            self._recovery_task = None

        if self._polling_task:
            self._polling_task.cancel()
            try:
                await self._polling_task
            except asyncio.CancelledError:
                pass

        # Close all bot sessions
        for bot in self.bots.values():
            try:
                await bot.session.close()
            except Exception as e:
                logger.warning(f"Error closing bot session: {e}")

        logger.info("Polling stopped")

    @property
    def is_polling(self) -> bool:
        """Check if polling is active."""
        return self._is_polling

    @property
    def polling_healthy(self) -> bool:
        """Check if polling is healthy (active and not in recovery)."""
        return self._is_polling and self._polling_failed_at is None

    @property
    def polling_failed_at(self) -> Optional[datetime]:
        """Get timestamp when polling failed (None if healthy)."""
        return self._polling_failed_at

    @property
    def active_bots_count(self) -> int:
        """Get count of active bots."""
        return len(self.bots)

    @property
    def polling_bots_count(self) -> int:
        """Get count of bots included in polling (same as active when polling)."""
        return len(self.bots) if self._is_polling else 0
