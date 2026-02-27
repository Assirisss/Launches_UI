"""Database operations for Telegram Bot Worker."""
import asyncpg
from typing import Optional, Dict, Any, List
from datetime import datetime
import json
from cryptography.fernet import Fernet
from config import settings


class Database:
    """Database client for bot operations."""

    def __init__(self, pool: asyncpg.Pool, encryption_key: str):
        """Initialize database client.

        Args:
            pool: asyncpg connection pool
            encryption_key: Fernet key for token decryption
        """
        self.pool = pool
        self.cipher = Fernet(encryption_key.encode()) if encryption_key else None

    def _decrypt_token(self, encrypted_token: str) -> str:
        """Decrypt bot token.

        Args:
            encrypted_token: Encrypted token from database

        Returns:
            Decrypted token
        """
        if not self.cipher:
            raise ValueError(
                "BOT_TOKEN_ENCRYPTION_KEY is not configured. "
                "Cannot decrypt bot tokens without encryption key."
            )
        return self.cipher.decrypt(encrypted_token.encode()).decode()

    async def get_running_bots(self) -> List[Dict[str, Any]]:
        """Get all bots with status='running' from database.

        Returns:
            List of bot configurations
        """
        async with self.pool.acquire(timeout=10) as conn:
            rows = await conn.fetch(
                """
                SELECT id, bot_token_encrypted, name, admin_user_id, updated_at,
                       welcome_message, completion_message, completion_media_id,
                       completion_media_type, already_completed_message
                FROM telegram_bots
                WHERE status = 'running'
                ORDER BY created_at
                """
            )

            bots = []
            for row in rows:
                bot_id = row["id"]

                # Get questions for this bot
                questions = await self._get_bot_questions(conn, bot_id)

                bots.append({
                    "bot_id": bot_id,
                    "token": self._decrypt_token(row["bot_token_encrypted"]),
                    "name": row["name"],
                    "admin_user_id": row["admin_user_id"],
                    "questions": questions,
                    "updated_at": row["updated_at"],
                    # Message customization fields
                    "welcome_message": row["welcome_message"],
                    "completion_message": row["completion_message"],
                    "completion_media_id": row["completion_media_id"],
                    "completion_media_type": row["completion_media_type"],
                    "already_completed_message": row["already_completed_message"],
                })

            return bots

    async def _get_bot_questions(
        self, conn: asyncpg.Connection, bot_id: str
    ) -> List[Dict[str, Any]]:
        """Get questions for a bot.

        Args:
            conn: Database connection
            bot_id: Bot ID

        Returns:
            List of questions with options
        """
        question_rows = await conn.fetch(
            """
            SELECT id, question_text, question_order
            FROM bot_questions
            WHERE bot_id = $1
            ORDER BY question_order
            """,
            bot_id,
        )

        questions = []
        for q_row in question_rows:
            question_id = q_row["id"]

            # Get options for this question
            option_rows = await conn.fetch(
                """
                SELECT id, option_text, option_order
                FROM bot_question_options
                WHERE question_id = $1
                ORDER BY option_order
                """,
                question_id,
            )

            options = [
                {
                    "id": opt["id"],
                    "text": opt["option_text"],
                    "order": opt["option_order"],
                }
                for opt in option_rows
            ]

            questions.append({
                "id": q_row["id"],
                "question_text": q_row["question_text"],
                "order": q_row["question_order"],
                "options": options,
            })

        return questions

    async def get_or_create_session(
        self, bot_id: str, telegram_user_id: int, user_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Get or create bot response session for user.

        Args:
            bot_id: Bot ID
            telegram_user_id: Telegram user ID
            user_data: User data from Telegram (username, first_name, etc.)

        Returns:
            Session data
        """
        async with self.pool.acquire(timeout=10) as conn:
            row = await conn.fetchrow(
                """
                SELECT id, responses, completed_at, started_at
                FROM bot_responses
                WHERE bot_id = $1 AND telegram_user_id = $2
                """,
                bot_id,
                telegram_user_id,
            )

            if row:
                return {
                    "id": row["id"],
                    "responses": json.loads(row["responses"]) if row["responses"] else {},
                    "completed_at": row["completed_at"],
                    "started_at": row["started_at"],
                }

            # Create new session (use UPSERT to handle race conditions)
            session_id = f"{bot_id}_{telegram_user_id}_{int(datetime.utcnow().timestamp())}"
            row = await conn.fetchrow(
                """
                INSERT INTO bot_responses (
                    id, bot_id, telegram_user_id, telegram_username,
                    telegram_first_name, telegram_last_name, responses, started_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
                ON CONFLICT (bot_id, telegram_user_id) DO UPDATE
                SET telegram_username = EXCLUDED.telegram_username,
                    telegram_first_name = EXCLUDED.telegram_first_name,
                    telegram_last_name = EXCLUDED.telegram_last_name
                RETURNING id, responses, completed_at, started_at
                """,
                session_id,
                bot_id,
                telegram_user_id,
                user_data.get("username"),
                user_data.get("first_name"),
                user_data.get("last_name"),
                json.dumps({}),
            )

            return {
                "id": row["id"],
                "responses": json.loads(row["responses"]) if row["responses"] else {},
                "completed_at": row["completed_at"],
                "started_at": row["started_at"],
            }

    async def save_answer(
        self,
        bot_id: str,
        telegram_user_id: int,
        question_key: str,
        answer_text: str,
    ) -> None:
        """Save user answer to database.

        Args:
            bot_id: Bot ID
            telegram_user_id: Telegram user ID
            question_key: Question key (e.g., "question_0")
            answer_text: Answer text
        """
        async with self.pool.acquire(timeout=10) as conn:
            # Get current responses
            row = await conn.fetchrow(
                """
                SELECT responses
                FROM bot_responses
                WHERE bot_id = $1 AND telegram_user_id = $2
                """,
                bot_id,
                telegram_user_id,
            )

            if not row:
                return

            responses = json.loads(row["responses"]) if row["responses"] else {}
            responses[question_key] = answer_text

            # Update responses
            await conn.execute(
                """
                UPDATE bot_responses
                SET responses = $1
                WHERE bot_id = $2 AND telegram_user_id = $3
                """,
                json.dumps(responses),
                bot_id,
                telegram_user_id,
            )

    async def complete_session(self, bot_id: str, telegram_user_id: int) -> None:
        """Mark session as completed.

        Args:
            bot_id: Bot ID
            telegram_user_id: Telegram user ID
        """
        async with self.pool.acquire(timeout=10) as conn:
            await conn.execute(
                """
                UPDATE bot_responses
                SET completed_at = NOW()
                WHERE bot_id = $1 AND telegram_user_id = $2 AND completed_at IS NULL
                """,
                bot_id,
                telegram_user_id,
            )


async def create_db_pool() -> asyncpg.Pool:
    """Create database connection pool.

    Returns:
        asyncpg connection pool
    """
    return await asyncpg.create_pool(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password,
        database=settings.postgres_db,
        min_size=2,
        max_size=10,
        command_timeout=30,
    )
