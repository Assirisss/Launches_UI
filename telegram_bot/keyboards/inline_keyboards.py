"""Inline keyboard builders."""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def create_question_keyboard(question: dict, question_index: int) -> InlineKeyboardMarkup:
    """
    Create inline keyboard for question.

    Args:
        question: Question dict with 'options' list
        question_index: Index of current question (0, 1, 2, ...)

    Returns:
        InlineKeyboardMarkup with buttons for each option
    """
    buttons = []

    for option in question["options"]:
        # Callback data format: "answer:{question_index}:{option_text}"
        # Truncate option_text if too long (Telegram limit is 64 bytes)
        option_text = option["option_text"][:50]
        callback_data = f"answer:{question_index}:{option_text}"

        # Telegram callback_data has 64 bytes limit
        if len(callback_data.encode('utf-8')) > 64:
            # Truncate further if needed
            option_text = option["option_text"][:30]
            callback_data = f"answer:{question_index}:{option_text}"

        button = InlineKeyboardButton(
            text=option["option_text"],
            callback_data=callback_data
        )
        buttons.append([button])  # Each button on separate row

    return InlineKeyboardMarkup(inline_keyboard=buttons)
