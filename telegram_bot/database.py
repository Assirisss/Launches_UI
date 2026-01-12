"""Database operations for bot."""
import json
import uuid
import asyncpg
import logging
from datetime import datetime
from typing import Optional, Dict

from config import DB_CONFIG

logger = logging.getLogger(__name__)

_pool = None


async def init_db():
    """Initialize database connection pool."""
    global _pool
    _pool = await asyncpg.create_pool(**DB_CONFIG)
    logger.info("Database connection pool created")


async def create_or_get_user_session(
    bot_id: str,
    telegram_user_id: int,
    telegram_username: Optional[str],
    telegram_first_name: Optional[str],
    telegram_last_name: Optional[str]
) -> dict:
    """
    Create or get existing user session.

    Args:
        bot_id: Bot ID
        telegram_user_id: Telegram user ID
        telegram_username: Telegram username
        telegram_first_name: Telegram first name
        telegram_last_name: Telegram last name

    Returns:
        User session dict with responses
    """
    async with _pool.acquire() as conn:
        # Check if session already exists
        row = await conn.fetchrow(
            "SELECT * FROM bot_responses WHERE bot_id = $1 AND telegram_user_id = $2",
            bot_id, telegram_user_id
        )

        if row:
            result = dict(row)
            # Parse responses JSON string to dict
            if result.get("responses"):
                result["responses"] = json.loads(result["responses"]) if isinstance(result["responses"], str) else result["responses"]
            return result

        # Create new session
        session_id = str(uuid.uuid4())
        now = datetime.utcnow()

        await conn.execute(
            """
            INSERT INTO bot_responses
            (id, bot_id, telegram_user_id, telegram_username,
             telegram_first_name, telegram_last_name, responses, started_at, completed_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            """,
            session_id, bot_id, telegram_user_id, telegram_username,
            telegram_first_name, telegram_last_name, json.dumps({}), now, None
        )

        logger.info(f"User session created: {telegram_user_id}")

        return {
            "id": session_id,
            "bot_id": bot_id,
            "telegram_user_id": telegram_user_id,
            "responses": {}
        }


async def save_user_answer(
    bot_id: str,
    telegram_user_id: int,
    question_index: int,
    answer: str
):
    """
    Save user answer for question.

    Args:
        bot_id: Bot ID
        telegram_user_id: Telegram user ID
        question_index: Question index (0, 1, 2, ...)
        answer: User's answer text
    """
    async with _pool.acquire() as conn:
        # Get current responses
        row = await conn.fetchrow(
            "SELECT responses FROM bot_responses WHERE bot_id = $1 AND telegram_user_id = $2",
            bot_id, telegram_user_id
        )

        # Parse JSON string to dict
        if row and row["responses"]:
            responses = json.loads(row["responses"]) if isinstance(row["responses"], str) else row["responses"]
        else:
            responses = {}

        # Add new answer
        responses[f"question_{question_index}"] = answer

        # Update in DB
        await conn.execute(
            "UPDATE bot_responses SET responses = $1 WHERE bot_id = $2 AND telegram_user_id = $3",
            json.dumps(responses), bot_id, telegram_user_id
        )

        logger.info(f"Answer saved for user {telegram_user_id}, question {question_index}")


async def complete_user_session(bot_id: str, telegram_user_id: int):
    """
    Mark user session as completed.

    Args:
        bot_id: Bot ID
        telegram_user_id: Telegram user ID
    """
    now = datetime.utcnow()
    async with _pool.acquire() as conn:
        await conn.execute(
            "UPDATE bot_responses SET completed_at = $1 WHERE bot_id = $2 AND telegram_user_id = $3",
            now, bot_id, telegram_user_id
        )

    logger.info(f"User session completed: {telegram_user_id}")
