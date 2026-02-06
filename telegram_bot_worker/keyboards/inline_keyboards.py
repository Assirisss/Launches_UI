"""Inline keyboard generators for bot questions."""
from typing import List, Dict, Any
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def create_inline_keyboard(
    options: List[Dict[str, Any]], question_index: int
) -> InlineKeyboardMarkup:
    """Create inline keyboard for question options.

    Args:
        options: List of option dictionaries with 'id', 'text', 'order'
        question_index: Index of the question (for callback data)

    Returns:
        InlineKeyboardMarkup with option buttons
    """
    # Sort options by order
    sorted_options = sorted(options, key=lambda x: x.get("order", 0))

    # Create buttons (one per row)
    buttons = []
    for option in sorted_options:
        button = InlineKeyboardButton(
            text=option["text"],
            callback_data=f"answer:{question_index}:{option['text']}",
        )
        buttons.append([button])

    return InlineKeyboardMarkup(inline_keyboard=buttons)
