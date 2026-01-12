"""Bot response service for reading and exporting user responses."""
import csv
import io
import json
import logging
from typing import List, Dict, Optional
from datetime import datetime

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)


async def get_responses_by_bot(
    bot_id: str,
    skip: int = 0,
    limit: int = 100
) -> List[dict]:
    """
    Get user responses for a bot with pagination.

    Args:
        bot_id: Bot ID
        skip: Number of records to skip
        limit: Maximum number of records to return

    Returns:
        List of responses
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT * FROM bot_responses
            WHERE bot_id = $1
            ORDER BY completed_at DESC
            LIMIT $2 OFFSET $3
            """,
            bot_id, limit, skip
        )

        # Parse JSON responses field
        results = []
        for row in rows:
            result = dict(row)
            if result.get("responses"):
                result["responses"] = json.loads(result["responses"]) if isinstance(result["responses"], str) else result["responses"]
            results.append(result)

        return results


async def get_response_by_id(response_id: str) -> Optional[dict]:
    """
    Get single response by ID.

    Args:
        response_id: Response ID

    Returns:
        Response dict or None if not found
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM bot_responses WHERE id = $1",
            response_id
        )

        return dict(row) if row else None


async def get_response_stats(bot_id: str) -> dict:
    """
    Get statistics for bot responses.

    Args:
        bot_id: Bot ID

    Returns:
        Statistics dict with total count, completion rate, etc.
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Total responses
        total = await conn.fetchval(
            "SELECT COUNT(*) FROM bot_responses WHERE bot_id = $1",
            bot_id
        )

        # Completed vs started
        completed_count = await conn.fetchval(
            """
            SELECT COUNT(*) FROM bot_responses
            WHERE bot_id = $1 AND completed_at IS NOT NULL
            """,
            bot_id
        )

        # Get latest response time
        latest = await conn.fetchval(
            """
            SELECT MAX(completed_at) FROM bot_responses
            WHERE bot_id = $1
            """,
            bot_id
        )

        # Response distribution by date
        daily_counts = await conn.fetch(
            """
            SELECT DATE(completed_at) as date, COUNT(*) as count
            FROM bot_responses
            WHERE bot_id = $1 AND completed_at IS NOT NULL
            GROUP BY DATE(completed_at)
            ORDER BY date DESC
            LIMIT 30
            """,
            bot_id
        )

        return {
            "total_responses": total or 0,
            "completed_responses": completed_count or 0,
            "completion_rate": (completed_count / total * 100) if total > 0 else 0,
            "latest_response": latest.isoformat() if latest else None,
            "daily_distribution": [
                {"date": row["date"].isoformat(), "count": row["count"]}
                for row in daily_counts
            ]
        }


async def export_responses_csv(bot_id: str) -> str:
    """
    Export bot responses as CSV string.

    Args:
        bot_id: Bot ID

    Returns:
        CSV string with all responses
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        responses = await conn.fetch(
            """
            SELECT
                telegram_user_id,
                telegram_username,
                telegram_first_name,
                telegram_last_name,
                responses,
                started_at,
                completed_at
            FROM bot_responses
            WHERE bot_id = $1
            ORDER BY completed_at DESC
            """,
            bot_id
        )

        if not responses:
            return ""

        # Parse JSON responses field
        parsed_responses = []
        for row in responses:
            result = dict(row)
            if result.get("responses"):
                result["responses"] = json.loads(result["responses"]) if isinstance(result["responses"], str) else result["responses"]
            parsed_responses.append(result)

        # Create CSV in memory
        output = io.StringIO()
        writer = csv.writer(output)

        # Get all possible question keys from first response
        first_response = parsed_responses[0]
        question_keys = sorted(first_response["responses"].keys())

        # Write header
        headers = [
            "Telegram User ID",
            "Username",
            "First Name",
            "Last Name",
            "Started At",
            "Completed At"
        ] + [key.replace("_", " ").title() for key in question_keys]

        writer.writerow(headers)

        # Write data rows
        for response in parsed_responses:
            row = [
                response["telegram_user_id"],
                response["telegram_username"] or "",
                response["telegram_first_name"] or "",
                response["telegram_last_name"] or "",
                response["started_at"].isoformat() if response["started_at"] else "",
                response["completed_at"].isoformat() if response["completed_at"] else ""
            ]

            # Add answer for each question
            for key in question_keys:
                row.append(response["responses"].get(key, ""))

            writer.writerow(row)

        return output.getvalue()


async def delete_response(response_id: str) -> bool:
    """
    Delete a single response.

    Args:
        response_id: Response ID

    Returns:
        True if deleted, False if not found
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM bot_responses WHERE id = $1",
            response_id
        )

    deleted = result.split()[-1] == "1"
    if deleted:
        logger.info(f"Response deleted: {response_id}")

    return deleted


async def delete_all_responses(bot_id: str) -> int:
    """
    Delete all responses for a bot.

    Args:
        bot_id: Bot ID

    Returns:
        Number of deleted responses
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM bot_responses WHERE bot_id = $1",
            bot_id
        )

    count = int(result.split()[-1])
    logger.info(f"Deleted {count} responses for bot {bot_id}")

    return count


async def get_answer_distribution(bot_id: str) -> dict:
    """
    Get answer distribution statistics for each question.

    Args:
        bot_id: Bot ID

    Returns:
        Dictionary with question-wise answer distribution
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Get all questions with their options
        questions_rows = await conn.fetch(
            """
            SELECT q.id, q.question_order, q.question_text
            FROM bot_questions q
            WHERE q.bot_id = $1
            ORDER BY q.question_order
            """,
            bot_id
        )

        # Get all options for these questions
        question_options = {}
        for q_row in questions_rows:
            options_rows = await conn.fetch(
                """
                SELECT option_text, option_order
                FROM bot_question_options
                WHERE question_id = $1
                ORDER BY option_order
                """,
                q_row["id"]
            )
            question_options[q_row["question_order"]] = {
                "question_text": q_row["question_text"],
                "options": [opt["option_text"] for opt in options_rows]
            }

        # Get all responses
        responses = await conn.fetch(
            """
            SELECT responses FROM bot_responses
            WHERE bot_id = $1 AND completed_at IS NOT NULL
            """,
            bot_id
        )

        total_responses = len(responses) if responses else 0

        # Parse JSON responses
        parsed_responses = []
        for row in responses:
            if row["responses"]:
                resp = json.loads(row["responses"]) if isinstance(row["responses"], str) else row["responses"]
                parsed_responses.append(resp)

        # Calculate distribution for each question
        result = []
        for question_order in sorted(question_options.keys()):
            question_info = question_options[question_order]
            question_key = f"question_{question_order}"

            # Initialize all options with 0
            answer_counts = {option: 0 for option in question_info["options"]}

            # Count actual responses
            for response in parsed_responses:
                if question_key in response:
                    answer = response[question_key]
                    if answer in answer_counts:
                        answer_counts[answer] += 1
                    else:
                        # Answer not in predefined options (shouldn't happen, but handle it)
                        answer_counts[answer] = 1

            # Format results
            answers_data = []
            for answer, count in answer_counts.items():
                answers_data.append({
                    "answer": answer,
                    "count": count,
                    "percentage": round(count / total_responses * 100, 1) if total_responses > 0 else 0
                })

            # Keep original order from options (don't sort by count)
            # answers_data is already in the order of question_info["options"]

            result.append({
                "question_key": question_key,
                "question_index": question_order,
                "question_text": question_info["question_text"],
                "total_responses": total_responses,
                "answers": answers_data
            })

        return {"questions": result}
