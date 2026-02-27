"""Bot context middleware for multi-tenancy isolation."""
import logging
import traceback
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update, CallbackQuery, Message

from bot_manager import BotManager

logger = logging.getLogger(__name__)


class BotContextMiddleware(BaseMiddleware):
    """Middleware to inject bot-specific context into handlers.

    This ensures each handler only sees data for its specific bot,
    preventing data leakage between bots in multibot mode.
    """

    def __init__(self, bot_manager: BotManager):
        """Initialize middleware.

        Args:
            bot_manager: BotManager instance to lookup bot configs
        """
        super().__init__()
        self.bot_manager = bot_manager

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        """Process event and inject bot context.

        Args:
            handler: Next handler in chain
            event: Telegram event (Message, CallbackQuery, etc.)
            data: Handler data dictionary

        Returns:
            Handler result
        """
        # Get Bot instance from data
        bot = data.get("bot")
        if not bot:
            logger.error("Bot instance not found in data")
            return await handler(event, data)

        # Find bot_id by Bot instance
        bot_id = self.bot_manager.get_bot_by_instance(bot)
        if not bot_id:
            logger.error("Bot not found in BotManager")
            return await handler(event, data)

        # Get bot config
        bot_config = self.bot_manager.get_bot_config(bot_id)
        if not bot_config:
            logger.error(f"Config not found for bot {bot_id}")
            return await handler(event, data)

        # Inject bot-specific data
        data["bot_id"] = bot_id
        data["questions"] = bot_config["questions"]
        data["admin_user_id"] = bot_config["admin_user_id"]
        data["welcome_message"] = bot_config.get("welcome_message", "Добро пожаловать! 👋")
        data["completion_message"] = bot_config.get("completion_message", "Спасибо за участие!")
        data["completion_media"] = bot_config.get("completion_media")
        data["already_completed_message"] = bot_config.get("already_completed_message", "Вы уже прошли опрос.")
        # Database is injected via dispatcher workflow_data

        logger.debug(
            f"Injected context for bot {bot_id}: "
            f"{len(bot_config['questions'])} questions"
        )

        # Call handler with updated data, catch unhandled exceptions
        try:
            return await handler(event, data)
        except Exception as e:
            logger.error(
                f"Unhandled error in handler for bot {bot_id}: {e}\n"
                f"{traceback.format_exc()}"
            )
            # Notify the user so the bot doesn't appear frozen
            try:
                if isinstance(event, CallbackQuery):
                    await event.answer(
                        "Произошла ошибка. Попробуйте ещё раз.",
                        show_alert=True,
                    )
                elif isinstance(event, Message):
                    await event.answer("Произошла ошибка. Попробуйте позже.")
            except Exception as notify_err:
                logger.error(f"Failed to send error notification: {notify_err}")
            return None
