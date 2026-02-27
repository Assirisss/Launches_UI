"""Database synchronization service."""
import asyncio
import base64
import logging
from pathlib import Path
from typing import Dict, Set, Optional, Any
from datetime import datetime

from bot_manager import BotManager
from database import Database

logger = logging.getLogger(__name__)


class DatabaseSyncService:
    """Automatically syncs bots from PostgreSQL database."""

    def __init__(
        self,
        bot_manager: BotManager,
        database: Database,
        sync_interval: int = 10,
    ):
        """Initialize DatabaseSyncService.

        Args:
            bot_manager: BotManager instance
            database: Database client
            sync_interval: Sync interval in seconds
        """
        self.bot_manager = bot_manager
        self.database = database
        self.sync_interval = sync_interval

        # Tracking state
        self._known_bots: Dict[str, datetime] = {}  # bot_id -> updated_at
        self._sync_task: asyncio.Task = None
        self._running = False

    async def start(self) -> None:
        """Start background sync loop."""
        if self._running:
            logger.warning("DatabaseSyncService already running")
            return

        logger.info(f"Starting DatabaseSyncService (interval: {self.sync_interval}s)")
        self._running = True

        # Initial sync
        await self._sync_from_db()

        # Start background task
        self._sync_task = asyncio.create_task(self._sync_loop())

    async def stop(self) -> None:
        """Stop background sync loop."""
        if not self._running:
            return

        logger.info("Stopping DatabaseSyncService")
        self._running = False

        if self._sync_task:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass

        logger.info("DatabaseSyncService stopped")

    async def _sync_loop(self) -> None:
        """Background sync loop."""
        while self._running:
            try:
                await asyncio.sleep(self.sync_interval)
                await self._sync_from_db()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Sync error: {e}", exc_info=True)

    async def _sync_from_db(self) -> None:
        """Sync bots from database.

        Logic:
        1. Get all running bots from DB
        2. Compare with current state
        3. Add new bots
        4. Remove deleted bots
        5. Update changed bots (by updated_at timestamp)
        """
        try:
            # Get bots from database
            db_bots = await self.database.get_running_bots()

            db_bot_ids = {bot["bot_id"] for bot in db_bots}
            current_bot_ids = set(self.bot_manager.bots.keys())

            # Find new bots (in DB but not in manager)
            new_bot_ids = db_bot_ids - current_bot_ids

            # Find removed bots (in manager but not in DB)
            removed_bot_ids = current_bot_ids - db_bot_ids

            # Find potentially updated bots (compare updated_at)
            updated_bot_ids: Set[str] = set()
            for bot in db_bots:
                bot_id = bot["bot_id"]
                updated_at = bot["updated_at"]

                if bot_id in self._known_bots:
                    # Check if updated_at changed
                    if self._known_bots[bot_id] != updated_at:
                        updated_bot_ids.add(bot_id)
                        logger.info(
                            f"Bot {bot_id} updated: "
                            f"{self._known_bots[bot_id]} -> {updated_at}"
                        )

            # Process changes
            if new_bot_ids:
                logger.info(f"Adding {len(new_bot_ids)} new bots: {new_bot_ids}")

            if removed_bot_ids:
                logger.info(f"Removing {len(removed_bot_ids)} bots: {removed_bot_ids}")

            if updated_bot_ids:
                logger.info(f"Updating {len(updated_bot_ids)} bots: {updated_bot_ids}")

            # Add new bots
            for bot in db_bots:
                bot_id = bot["bot_id"]
                if bot_id in new_bot_ids:
                    # Load completion media from filesystem if configured
                    completion_media = await self._load_completion_media(bot)

                    await self.bot_manager.add_bot(
                        bot_id=bot_id,
                        token=bot["token"],
                        questions=bot["questions"],
                        admin_user_id=bot["admin_user_id"],
                        welcome_message=bot.get("welcome_message") or "Добро пожаловать! 👋",
                        completion_message=bot.get("completion_message") or "Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены.",
                        completion_media=completion_media,
                        already_completed_message=bot.get("already_completed_message") or "Вы уже прошли опрос. Спасибо за участие! ✅",
                    )
                    self._known_bots[bot_id] = bot["updated_at"]

            # Remove deleted bots
            for bot_id in removed_bot_ids:
                await self.bot_manager.remove_bot(bot_id)
                del self._known_bots[bot_id]

            # Update changed bots (full config update including messages and media)
            for bot in db_bots:
                bot_id = bot["bot_id"]
                if bot_id in updated_bot_ids:
                    # Load completion media from filesystem if configured
                    completion_media = await self._load_completion_media(bot)

                    await self.bot_manager.update_bot_config(
                        bot_id=bot_id,
                        questions=bot["questions"],
                        welcome_message=bot.get("welcome_message") or "Добро пожаловать! 👋",
                        completion_message=bot.get("completion_message") or "Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены.",
                        completion_media=completion_media,
                        already_completed_message=bot.get("already_completed_message") or "Вы уже прошли опрос. Спасибо за участие! ✅",
                    )
                    self._known_bots[bot_id] = bot["updated_at"]

            # Log sync summary
            if new_bot_ids or removed_bot_ids or updated_bot_ids:
                logger.info(
                    f"Sync completed: "
                    f"{len(new_bot_ids)} added, "
                    f"{len(removed_bot_ids)} removed, "
                    f"{len(updated_bot_ids)} updated"
                )

        except Exception as e:
            logger.error(f"Failed to sync from database: {e}", exc_info=True)

    async def force_sync(self) -> Dict[str, int]:
        """Force immediate sync from database.

        Returns:
            Dictionary with sync statistics
        """
        logger.info("Force sync requested")

        # Clear known bots to force full resync
        before_count = len(self._known_bots)
        self._known_bots.clear()

        await self._sync_from_db()

        after_count = len(self._known_bots)

        return {
            "before": before_count,
            "after": after_count,
            "active_bots": self.bot_manager.active_bots_count,
            "polling_bots": self.bot_manager.polling_bots_count,
        }

    async def _load_completion_media(self, bot: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Load completion media from filesystem.

        Args:
            bot: Bot data from database including completion_media_id and completion_media_type

        Returns:
            Media data dict with filename, content_base64, mime_type, media_type or None
        """
        media_id = bot.get("completion_media_id")
        media_type = bot.get("completion_media_type")

        if not media_id or not media_type:
            return None

        try:
            # Get material info from database
            async with self.database.pool.acquire() as conn:
                material = await conn.fetchrow(
                    "SELECT filename, mime_type FROM materials WHERE id = $1",
                    media_id
                )

            if not material:
                logger.warning(f"Material {media_id} not found in database")
                return None

            # Build file path: /app/materials/{admin_user_id}/{material_id}_{safe_filename}
            admin_user_id = bot.get("admin_user_id")
            filename = material["filename"]

            # Sanitize filename the same way as material_service.py does
            safe_filename = "".join(c for c in filename if c.isalnum() or c in ".-_ ")
            safe_filename = safe_filename.strip()

            file_path = Path("/app/materials") / admin_user_id / f"{media_id}_{safe_filename}"
            logger.debug(f"Looking for completion media at: {file_path}")

            if not file_path.exists():
                logger.warning(f"Completion media file not found: {file_path}")
                return None

            # Check file size (Telegram API limit: 50 MB)
            file_size = file_path.stat().st_size
            if file_size > 50 * 1024 * 1024:
                logger.warning(
                    f"Completion media file too large ({file_size / 1024 / 1024:.1f} MB): {file_path}. "
                    "Telegram API limit is 50 MB. Skipping."
                )
                return None

            # Read and encode file
            with open(file_path, "rb") as f:
                file_bytes = f.read()

            logger.info(f"Loaded completion media for bot {bot['bot_id']}: {filename} ({len(file_bytes)} bytes)")

            return {
                "filename": filename,
                "content_base64": base64.b64encode(file_bytes).decode(),
                "mime_type": material["mime_type"] or "application/octet-stream",
                "media_type": media_type,
            }

        except Exception as e:
            logger.error(f"Failed to load completion media for bot {bot['bot_id']}: {e}", exc_info=True)
            return None
