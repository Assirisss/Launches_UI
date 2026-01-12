"""Telegram bot main entry point."""
import asyncio
import logging
import json
import sys

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from config import BOT_TOKEN, BOT_ID, QUESTIONS_CONFIG
from database import init_db
from handlers import start_handler, callback_handler
from middleware import BotContextMiddleware

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)

logger = logging.getLogger(__name__)


async def main():
    """Start bot."""
    logger.info(f"Starting bot {BOT_ID}...")

    # Validate environment
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN not set")
        return

    if not BOT_ID:
        logger.error("BOT_ID not set")
        return

    if not QUESTIONS_CONFIG:
        logger.error("QUESTIONS_CONFIG not set")
        return

    # Initialize database
    try:
        await init_db()
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}", exc_info=True)
        return

    # Load questions config
    try:
        questions = json.loads(QUESTIONS_CONFIG)
        logger.info(f"Loaded {len(questions)} questions for bot {BOT_ID}")
    except Exception as e:
        logger.error(f"Failed to parse QUESTIONS_CONFIG: {e}", exc_info=True)
        return

    if not questions:
        logger.error("No questions configured")
        return

    # Initialize bot
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    # Register middleware to inject bot context (must be before routers)
    bot_context_middleware = BotContextMiddleware(bot_id=BOT_ID, questions=questions)
    dp.message.middleware(bot_context_middleware)
    dp.callback_query.middleware(bot_context_middleware)

    # Register handlers
    dp.include_router(start_handler.router)
    dp.include_router(callback_handler.router)

    # Start polling
    logger.info(f"Bot {BOT_ID} is running...")
    try:
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Bot polling error: {e}", exc_info=True)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
