"""Handler for /start command."""
import logging
from aiogram import Router, types
from aiogram.filters import CommandStart
from aiogram.types import Message

from keyboards.inline_keyboards import create_question_keyboard
from database import create_or_get_user_session

router = Router()
logger = logging.getLogger(__name__)


@router.message(CommandStart())
async def cmd_start(message: Message, bot_id: str, questions: list):
    """
    Handle /start command - show first question.

    Args:
        message: Telegram message
        bot_id: Bot ID from middleware
        questions: Questions list from middleware
    """

    if not questions:
        await message.answer("К сожалению, опросник пока пуст.")
        return

    # Create or get user session
    await create_or_get_user_session(
        bot_id=bot_id,
        telegram_user_id=message.from_user.id,
        telegram_username=message.from_user.username,
        telegram_first_name=message.from_user.first_name,
        telegram_last_name=message.from_user.last_name
    )

    # Show first question
    first_question = questions[0]
    keyboard = create_question_keyboard(
        question=first_question,
        question_index=0
    )

    await message.answer(
        text=first_question["question_text"],
        reply_markup=keyboard
    )

    logger.info(f"User {message.from_user.id} started survey")
