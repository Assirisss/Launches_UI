"""Callback query handler for question answers."""
import asyncio
import logging
from typing import List, Dict, Any, Optional
from aiogram.types import CallbackQuery

from keyboards.inline_keyboards import create_inline_keyboard

logger = logging.getLogger(__name__)


async def handle_answer(
    callback: CallbackQuery,
    bot_id: str,
    questions: List[Dict[str, Any]],
    database: Any,  # Injected via dependencies
    completion_message: str,  # Injected by BotContextMiddleware
    completion_media: Optional[Dict[str, Any]]  # Injected by BotContextMiddleware
) -> None:
    """Handle answer callback - save and show next question.

    Args:
        callback: Telegram callback query
        bot_id: Bot identifier (injected by BotContextMiddleware)
        questions: List of questions (injected by BotContextMiddleware)
        database: Database client (injected by dependencies)
        completion_message: Customizable completion message
        completion_media: Optional media data for completion message
    """
    # Parse callback data: "answer:0:Option A"
    try:
        parts = callback.data.split(":", 2)
        if len(parts) != 3:
            await callback.answer("Ошибка: неверный формат данных")
            return

        _, question_index_str, answer_text = parts
        question_index = int(question_index_str)
    except (ValueError, IndexError) as e:
        logger.error(f"Failed to parse callback data: {callback.data}, error: {e}")
        await callback.answer("Ошибка обработки ответа")
        return

    user_id = callback.from_user.id
    question_key = f"question_{question_index}"

    logger.info(
        f"User {user_id} answered question {question_index} "
        f"in bot {bot_id}: {answer_text}"
    )

    # Save answer to database (retry once on failure)
    save_ok = False
    for attempt in range(2):
        try:
            await database.save_answer(
                bot_id=bot_id,
                telegram_user_id=user_id,
                question_key=question_key,
                answer_text=answer_text,
            )
            save_ok = True
            break
        except Exception as e:
            logger.error(f"Failed to save answer (attempt {attempt + 1}/2): {e}", exc_info=True)
            if attempt == 0:
                await asyncio.sleep(1)

    if not save_ok:
        await callback.answer(
            "Не удалось сохранить ответ. Попробуйте ещё раз.",
            show_alert=True,
        )
        return

    # Check if there are more questions
    next_index = question_index + 1

    if next_index < len(questions):
        # Show next question
        next_question = questions[next_index]
        keyboard = create_inline_keyboard(next_question["options"], question_index=next_index)

        try:
            await callback.message.edit_text(
                next_question["question_text"],
                reply_markup=keyboard,
            )
        except Exception as e:
            logger.error(f"Failed to edit message: {e}")
            # Fallback: send new message
            await callback.message.answer(
                next_question["question_text"],
                reply_markup=keyboard,
            )
    else:
        # All questions answered - complete session (retry once on failure)
        session_completed = False
        for attempt in range(2):
            try:
                await database.complete_session(bot_id, user_id)
                session_completed = True
                break
            except Exception as e:
                logger.error(
                    f"Failed to complete session (attempt {attempt + 1}/2): {e}",
                    exc_info=True,
                )
                if attempt == 0:
                    await asyncio.sleep(1)

        if not session_completed:
            logger.critical(
                f"CRITICAL: Failed to complete session for user {user_id} in bot {bot_id} "
                "after 2 attempts. Session will remain open."
            )

        logger.info(f"User {user_id} completed survey in bot {bot_id}")

        # Send completion message with optional media
        if completion_media:
            # Has media - send it with caption
            import base64
            from aiogram.types import BufferedInputFile

            # Decode base64 with error handling
            try:
                file_bytes = base64.b64decode(completion_media["content_base64"])
            except Exception as e:
                logger.error(f"Failed to decode completion media base64: {e}")
                # Fallback to text only
                await callback.message.answer(completion_message, parse_mode="HTML")
                await callback.answer()
                return

            # Create file in memory
            input_file = BufferedInputFile(
                file=file_bytes,
                filename=completion_media["filename"]
            )

            # Send based on media type
            try:
                if completion_media["media_type"] == "photo":
                    await callback.message.answer_photo(
                        photo=input_file,
                        caption=completion_message,
                        parse_mode="HTML"
                    )
                elif completion_media["media_type"] == "video":
                    await callback.message.answer_video(
                        video=input_file,
                        caption=completion_message,
                        parse_mode="HTML"
                    )
                elif completion_media["media_type"] == "document":
                    await callback.message.answer_document(
                        document=input_file,
                        caption=completion_message,
                        parse_mode="HTML"
                    )
                else:
                    # Fallback - send as document
                    await callback.message.answer_document(
                        document=input_file,
                        caption=completion_message,
                        parse_mode="HTML"
                    )
            except Exception as e:
                logger.error(f"Failed to send media: {e}")
                # Fallback to text only
                await callback.message.answer(completion_message, parse_mode="HTML")

            # Remove buttons from previous message
            try:
                await callback.message.edit_reply_markup(reply_markup=None)
            except Exception:
                pass  # Ignore if message is too old

        else:
            # No media - just text
            try:
                await callback.message.edit_text(
                    completion_message,
                    parse_mode="HTML"
                )
            except Exception as e:
                logger.error(f"Failed to edit message: {e}")
                # Fallback: send new message
                await callback.answer()
                await callback.message.answer(
                    completion_message,
                    parse_mode="HTML"
                )

    # Acknowledge callback
    await callback.answer()
