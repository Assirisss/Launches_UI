"""Handler for inline button callbacks."""
import logging
from aiogram import Router, types, F
from aiogram.types import CallbackQuery

from keyboards.inline_keyboards import create_question_keyboard
from database import save_user_answer, complete_user_session

router = Router()
logger = logging.getLogger(__name__)


@router.callback_query(F.data.startswith("answer:"))
async def handle_answer(callback: CallbackQuery, bot_id: str, questions: list):
    """
    Handle inline button click.

    Callback data format: "answer:{question_index}:{option_text}"

    Args:
        callback: Telegram callback query
        bot_id: Bot ID from middleware
        questions: Questions list from middleware
    """

    # Parse callback data
    parts = callback.data.split(":", 2)
    if len(parts) < 3:
        await callback.answer("Ошибка данных")
        return

    question_index = int(parts[1])
    selected_option = parts[2]

    # Save answer
    await save_user_answer(
        bot_id=bot_id,
        telegram_user_id=callback.from_user.id,
        question_index=question_index,
        answer=selected_option
    )

    logger.info(f"User {callback.from_user.id} answered question {question_index}: {selected_option}")

    # Check if there are more questions
    next_question_index = question_index + 1

    if next_question_index < len(questions):
        # Show next question (EDIT message, not new)
        next_question = questions[next_question_index]
        keyboard = create_question_keyboard(
            question=next_question,
            question_index=next_question_index
        )

        await callback.message.edit_text(
            text=next_question["question_text"],
            reply_markup=keyboard
        )
    else:
        # Survey completed
        await complete_user_session(
            bot_id=bot_id,
            telegram_user_id=callback.from_user.id
        )

        await callback.message.edit_text(
            text="Спасибо за ответы! ✅"
        )

        logger.info(f"User {callback.from_user.id} completed survey")

    # Acknowledge callback
    await callback.answer()
