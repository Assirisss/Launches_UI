"""Bot question service for CRUD operations."""
import uuid
import logging
from datetime import datetime
from typing import List, Dict, Optional

from backend.app.services.expert_service import get_pool
from backend.app.services.telegram_bot_service import get_bot_config

logger = logging.getLogger(__name__)


async def can_edit_bot(admin_user_id: str) -> bool:
    """
    Check if bot can be edited (only when stopped).

    Args:
        admin_user_id: Admin user ID

    Raises:
        ValueError: If bot is running
    """
    bot = await get_bot_config(admin_user_id)
    if bot and bot["status"] == "running":
        raise ValueError("Cannot edit bot while it is running. Stop the bot first.")
    return True


async def create_question(
    bot_id: str,
    admin_user_id: str,
    question_text: str,
    question_order: int,
    options: List[Dict[str, any]]
) -> dict:
    """
    Create a question with options.

    Args:
        bot_id: Bot ID
        admin_user_id: Admin user ID
        question_text: Question text
        question_order: Order of the question (0, 1, 2, ...)
        options: List of dicts with 'option_text' and 'option_order'

    Returns:
        Created question with options

    Raises:
        ValueError: If bot is running or question_order already exists
    """
    await can_edit_bot(admin_user_id)

    question_id = str(uuid.uuid4())
    now = datetime.utcnow()

    pool = await get_pool()
    async with pool.acquire() as conn:
        # Check if question_order already exists
        existing = await conn.fetchval(
            "SELECT id FROM bot_questions WHERE bot_id = $1 AND question_order = $2",
            bot_id, question_order
        )
        if existing:
            raise ValueError(f"Question with order {question_order} already exists")

        # Insert question
        await conn.execute(
            """
            INSERT INTO bot_questions
            (id, bot_id, question_text, question_order, created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6)
            """,
            question_id, bot_id, question_text, question_order, now, now
        )

        # Insert options
        for option in options:
            option_id = str(uuid.uuid4())
            await conn.execute(
                """
                INSERT INTO bot_question_options
                (id, question_id, option_text, option_order, created_at)
                VALUES ($1, $2, $3, $4, $5)
                """,
                option_id,
                question_id,
                option["option_text"],
                option["option_order"],
                now
            )

    logger.info(f"Question created: {question_id} with {len(options)} options")
    return await get_question_by_id(question_id)


async def get_question_by_id(question_id: str) -> Optional[dict]:
    """
    Get question by ID with its options.

    Args:
        question_id: Question ID

    Returns:
        Question dict with options list, or None if not found
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Get question
        q_row = await conn.fetchrow(
            "SELECT * FROM bot_questions WHERE id = $1",
            question_id
        )
        if not q_row:
            return None

        question = dict(q_row)

        # Get options
        options_rows = await conn.fetch(
            """
            SELECT * FROM bot_question_options
            WHERE question_id = $1
            ORDER BY option_order ASC
            """,
            question_id
        )
        question["options"] = [dict(opt) for opt in options_rows]

        return question


async def get_questions_by_bot(bot_id: str) -> List[dict]:
    """
    Get all questions for a bot with their options.

    Args:
        bot_id: Bot ID

    Returns:
        List of questions with options, sorted by question_order
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Get questions
        questions_rows = await conn.fetch(
            """
            SELECT * FROM bot_questions
            WHERE bot_id = $1
            ORDER BY question_order ASC
            """,
            bot_id
        )

        questions = []
        for q_row in questions_rows:
            question = dict(q_row)

            # Get options
            options_rows = await conn.fetch(
                """
                SELECT * FROM bot_question_options
                WHERE question_id = $1
                ORDER BY option_order ASC
                """,
                question["id"]
            )
            question["options"] = [dict(opt) for opt in options_rows]
            questions.append(question)

        return questions


async def update_question(
    question_id: str,
    admin_user_id: str,
    question_text: Optional[str] = None,
    question_order: Optional[int] = None,
    options: Optional[List[Dict[str, any]]] = None
) -> dict:
    """
    Update question and optionally its options.

    Args:
        question_id: Question ID
        admin_user_id: Admin user ID
        question_text: New question text (optional)
        question_order: New question order (optional)
        options: New list of options (optional, replaces all existing)

    Returns:
        Updated question

    Raises:
        ValueError: If bot is running or question not found
    """
    await can_edit_bot(admin_user_id)

    question = await get_question_by_id(question_id)
    if not question:
        raise ValueError(f"Question {question_id} not found")

    pool = await get_pool()
    async with pool.acquire() as conn:
        # Update question
        updates = []
        values = []
        param_idx = 1

        if question_text is not None:
            updates.append(f"question_text = ${param_idx}")
            values.append(question_text)
            param_idx += 1

        if question_order is not None:
            # Check if new order conflicts with another question
            conflict = await conn.fetchval(
                """
                SELECT id FROM bot_questions
                WHERE bot_id = (SELECT bot_id FROM bot_questions WHERE id = $1)
                  AND question_order = $2 AND id != $1
                """,
                question_id, question_order
            )
            if conflict:
                raise ValueError(f"Question with order {question_order} already exists")

            updates.append(f"question_order = ${param_idx}")
            values.append(question_order)
            param_idx += 1

        if updates:
            updates.append(f"updated_at = ${param_idx}")
            values.append(datetime.utcnow())
            param_idx += 1
            values.append(question_id)

            query = f"UPDATE bot_questions SET {', '.join(updates)} WHERE id = ${param_idx}"
            await conn.execute(query, *values)

        # Update options if provided
        if options is not None:
            # Delete all existing options
            await conn.execute(
                "DELETE FROM bot_question_options WHERE question_id = $1",
                question_id
            )

            # Insert new options
            now = datetime.utcnow()
            for option in options:
                option_id = str(uuid.uuid4())
                await conn.execute(
                    """
                    INSERT INTO bot_question_options
                    (id, question_id, option_text, option_order, created_at)
                    VALUES ($1, $2, $3, $4, $5)
                    """,
                    option_id,
                    question_id,
                    option["option_text"],
                    option["option_order"],
                    now
                )

    logger.info(f"Question updated: {question_id}")
    return await get_question_by_id(question_id)


async def delete_question(question_id: str, admin_user_id: str) -> bool:
    """
    Delete question and its options.

    Args:
        question_id: Question ID
        admin_user_id: Admin user ID

    Returns:
        True if deleted, False if not found

    Raises:
        ValueError: If bot is running
    """
    await can_edit_bot(admin_user_id)

    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM bot_questions WHERE id = $1",
            question_id
        )

    deleted = result.split()[-1] == "1"
    if deleted:
        logger.info(f"Question deleted: {question_id}")

    return deleted


async def reorder_questions(bot_id: str, admin_user_id: str, question_orders: Dict[str, int]) -> List[dict]:
    """
    Reorder questions for a bot.

    Args:
        bot_id: Bot ID
        admin_user_id: Admin user ID
        question_orders: Dict mapping question_id to new question_order

    Returns:
        Updated list of questions

    Raises:
        ValueError: If bot is running or duplicate orders
    """
    await can_edit_bot(admin_user_id)

    # Check for duplicate orders
    orders = list(question_orders.values())
    if len(orders) != len(set(orders)):
        raise ValueError("Duplicate question orders provided")

    pool = await get_pool()
    async with pool.acquire() as conn:
        now = datetime.utcnow()
        for question_id, new_order in question_orders.items():
            await conn.execute(
                """
                UPDATE bot_questions
                SET question_order = $1, updated_at = $2
                WHERE id = $3 AND bot_id = $4
                """,
                new_order, now, question_id, bot_id
            )

    logger.info(f"Questions reordered for bot {bot_id}")
    return await get_questions_by_bot(bot_id)
