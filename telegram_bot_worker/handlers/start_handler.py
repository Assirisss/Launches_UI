"""Start command handler."""
import logging
from typing import List, Dict, Any
from aiogram.types import Message

from keyboards.inline_keyboards import create_inline_keyboard

logger = logging.getLogger(__name__)


async def cmd_start(
    message: Message,
    bot_id: str,
    questions: List[Dict[str, Any]],
    database: Any,  # Injected via dependencies
    welcome_message: str,  # Injected by BotContextMiddleware
    already_completed_message: str  # Injected by BotContextMiddleware
) -> None:
    """Handle /start command - show first question.

    Args:
        message: Telegram message
        bot_id: Bot identifier (injected by BotContextMiddleware)
        questions: List of questions (injected by BotContextMiddleware)
        database: Database client (injected by dependencies)
        welcome_message: Customizable welcome message
        already_completed_message: Message for users who already completed
    """
    user_id = message.from_user.id
    user_data = {
        "username": message.from_user.username,
        "first_name": message.from_user.first_name,
        "last_name": message.from_user.last_name,
    }

    logger.info(f"User {user_id} started bot {bot_id}")

    # Get or create session
    session = await database.get_or_create_session(bot_id, user_id, user_data)

    # Check if already completed
    if session.get("completed_at"):
        await message.answer(already_completed_message, parse_mode="HTML")
        return

    # Check if questions exist
    if not questions:
        await message.answer(
            "К сожалению, опрос еще не настроен. Пожалуйста, попробуйте позже."
        )
        return

    # Send welcome message FIRST (separate message)
    await message.answer(
        welcome_message,
        parse_mode="HTML"  # Support HTML formatting
    )

    # Send first question SECOND (separate message)
    first_question = questions[0]
    keyboard = create_inline_keyboard(first_question["options"], question_index=0)

    await message.answer(
        first_question["question_text"],
        reply_markup=keyboard,
    )
