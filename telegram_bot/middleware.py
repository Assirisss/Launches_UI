"""Middleware to inject bot context into handlers."""
from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject


class BotContextMiddleware(BaseMiddleware):
    """Middleware to inject bot_id and questions into handler data."""
    
    def __init__(self, bot_id: str, questions: list):
        self.bot_id = bot_id
        self.questions = questions
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        """Inject bot context into data."""
        data["bot_id"] = self.bot_id
        data["questions"] = self.questions
        return await handler(event, data)


