"""Telegram bot management service."""
import asyncio
import os
import uuid
import json
import httpx
import logging
from datetime import datetime
from typing import Optional, Dict, List
from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)

# Encryption key for bot tokens (must be in .env: BOT_TOKEN_ENCRYPTION_KEY)
ENCRYPTION_KEY = os.getenv("BOT_TOKEN_ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    raise ValueError(
        "BOT_TOKEN_ENCRYPTION_KEY environment variable is required. "
        "Generate one with: python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
    )

cipher = Fernet(ENCRYPTION_KEY.encode())

# Telegram Worker URL
WORKER_URL = os.getenv("TELEGRAM_WORKER_URL", "http://telegram-worker:8001")
logger.info(f"Telegram Worker URL: {WORKER_URL}")

# Worker API authentication secret
WORKER_AUTH_SECRET = os.getenv("WORKER_AUTH_SECRET", "")

def _worker_headers() -> dict:
    """Get headers for Worker API requests."""
    headers = {}
    if WORKER_AUTH_SECRET:
        headers["X-Worker-Secret"] = WORKER_AUTH_SECRET
    return headers

# Telegram API file size limit (50 MB)
MAX_MEDIA_SIZE = 50 * 1024 * 1024


async def init_telegram_bot_tables():
    """Initialize telegram bot tables in database."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Table: telegram_bots
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS telegram_bots (
                    id VARCHAR(255) PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    bot_token_encrypted TEXT NOT NULL,
                    admin_user_id VARCHAR(255) NOT NULL,
                    status VARCHAR(50) NOT NULL DEFAULT 'stopped',
                    container_id VARCHAR(255),
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL,
                    started_at TIMESTAMP,
                    stopped_at TIMESTAMP,
                    error_message TEXT,

                    CONSTRAINT fk_telegram_bots_admin FOREIGN KEY (admin_user_id)
                        REFERENCES users(id) ON DELETE CASCADE
                )
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_telegram_bots_admin
                ON telegram_bots(admin_user_id)
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_telegram_bots_status
                ON telegram_bots(status)
            """)

            # Table: bot_questions
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS bot_questions (
                    id VARCHAR(255) PRIMARY KEY,
                    bot_id VARCHAR(255) NOT NULL,
                    question_text TEXT NOT NULL,
                    question_order INTEGER NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL,

                    CONSTRAINT fk_bot_questions_bot FOREIGN KEY (bot_id)
                        REFERENCES telegram_bots(id) ON DELETE CASCADE,
                    CONSTRAINT unique_bot_question_order UNIQUE (bot_id, question_order)
                )
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bot_questions_bot
                ON bot_questions(bot_id)
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bot_questions_order
                ON bot_questions(bot_id, question_order)
            """)

            # Table: bot_question_options
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS bot_question_options (
                    id VARCHAR(255) PRIMARY KEY,
                    question_id VARCHAR(255) NOT NULL,
                    option_text VARCHAR(255) NOT NULL,
                    option_order INTEGER NOT NULL,
                    created_at TIMESTAMP NOT NULL,

                    CONSTRAINT fk_bot_options_question FOREIGN KEY (question_id)
                        REFERENCES bot_questions(id) ON DELETE CASCADE,
                    CONSTRAINT unique_question_option_order UNIQUE (question_id, option_order)
                )
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bot_options_question
                ON bot_question_options(question_id)
            """)

            # Table: bot_responses
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS bot_responses (
                    id VARCHAR(255) PRIMARY KEY,
                    bot_id VARCHAR(255) NOT NULL,
                    telegram_user_id BIGINT NOT NULL,
                    telegram_username VARCHAR(255),
                    telegram_first_name VARCHAR(255),
                    telegram_last_name VARCHAR(255),
                    responses JSONB NOT NULL,
                    started_at TIMESTAMP NOT NULL,
                    completed_at TIMESTAMP,

                    CONSTRAINT fk_bot_responses_bot FOREIGN KEY (bot_id)
                        REFERENCES telegram_bots(id) ON DELETE CASCADE,
                    CONSTRAINT unique_bot_user_response UNIQUE (bot_id, telegram_user_id)
                )
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bot_responses_bot
                ON bot_responses(bot_id)
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bot_responses_telegram_user
                ON bot_responses(telegram_user_id)
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bot_responses_completed
                ON bot_responses(completed_at DESC)
            """)

            # Add new columns for customizable messages and media
            await conn.execute("""
                DO $$ BEGIN
                    ALTER TABLE telegram_bots ADD COLUMN IF NOT EXISTS welcome_message TEXT DEFAULT 'Добро пожаловать! 👋';
                    ALTER TABLE telegram_bots ADD COLUMN IF NOT EXISTS completion_message TEXT DEFAULT 'Спасибо за участие в опросе! ✅

Ваши ответы сохранены.';
                    ALTER TABLE telegram_bots ADD COLUMN IF NOT EXISTS completion_media_id VARCHAR(255) DEFAULT NULL;
                    ALTER TABLE telegram_bots ADD COLUMN IF NOT EXISTS completion_media_type VARCHAR(20) DEFAULT NULL;
                    ALTER TABLE telegram_bots ADD COLUMN IF NOT EXISTS already_completed_message TEXT DEFAULT 'Вы уже прошли опрос. Спасибо за участие! ✅';
                END $$;
            """)

            # Add FK constraint for completion_media_id
            await conn.execute("""
                DO $$ BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint WHERE conname = 'fk_completion_media'
                    ) THEN
                        ALTER TABLE telegram_bots
                        ADD CONSTRAINT fk_completion_media
                        FOREIGN KEY (completion_media_id) REFERENCES materials(id) ON DELETE SET NULL;
                    END IF;
                END $$;
            """)

            logger.info("Telegram bot tables initialized successfully")

    except Exception as e:
        logger.error(f"Error initializing telegram bot tables: {e}", exc_info=True)
        raise


async def create_bot_config(
    name: str,
    bot_token: str,
    admin_user_id: str,
    welcome_message: str = "Добро пожаловать! 👋",
    completion_message: str = "Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены.",
    completion_media_id: Optional[str] = None,
    completion_media_type: Optional[str] = None,
    already_completed_message: str = "Вы уже прошли опрос. Спасибо за участие! ✅"
) -> dict:
    """
    Create bot configuration.

    Args:
        name: Bot name
        bot_token: Bot token from @BotFather (plain text)
        admin_user_id: Admin user ID who creates the bot
        welcome_message: Welcome message before first question
        completion_message: Message shown after completing survey
        completion_media_id: Material ID for completion media (optional)
        completion_media_type: Type of media ('photo', 'video', 'document')
        already_completed_message: Message shown if user already completed

    Returns:
        Created bot configuration

    Raises:
        ValueError: If admin already has a bot
    """
    # Check if this admin already has a bot (only one bot per admin)
    existing_bot = await get_bot_config(admin_user_id)
    if existing_bot:
        raise ValueError("You already have a bot. Delete your existing bot first.")

    # Encrypt token
    encrypted_token = cipher.encrypt(bot_token.encode()).decode()

    bot_id = str(uuid.uuid4())
    now = datetime.utcnow()

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO telegram_bots
            (id, name, bot_token_encrypted, admin_user_id, status,
             welcome_message, completion_message, completion_media_id,
             completion_media_type, already_completed_message,
             created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            """,
            bot_id, name, encrypted_token, admin_user_id, "stopped",
            welcome_message, completion_message, completion_media_id,
            completion_media_type, already_completed_message,
            now, now
        )

    logger.info(f"Bot config created: {bot_id} by admin {admin_user_id}")
    return await get_bot_config(admin_user_id)


async def get_bot_config(admin_user_id: str, decrypt_token: bool = False) -> Optional[dict]:
    """
    Get bot configuration for specific admin user.

    Args:
        admin_user_id: Admin user ID to filter by
        decrypt_token: Whether to decrypt and include bot_token in response

    Returns:
        Bot configuration dict or None if not found
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM telegram_bots WHERE admin_user_id = $1",
            admin_user_id
        )
        if not row:
            return None

        bot = dict(row)

        if decrypt_token:
            # Decrypt token (only for starting bot container)
            try:
                bot["bot_token"] = cipher.decrypt(
                    bot["bot_token_encrypted"].encode()
                ).decode()
            except Exception as e:
                logger.error(f"Error decrypting bot token: {e}")
                bot["bot_token"] = None

        # Remove encrypted token from response
        del bot["bot_token_encrypted"]

        return bot


async def update_bot_config(
    admin_user_id: str,
    name: Optional[str] = None,
    bot_token: Optional[str] = None,
    welcome_message: Optional[str] = None,
    completion_message: Optional[str] = None,
    completion_media_id: Optional[str] = None,
    completion_media_type: Optional[str] = None,
    already_completed_message: Optional[str] = None
) -> dict:
    """
    Update bot configuration for specific admin user.

    Args:
        admin_user_id: Admin user ID
        name: New bot name (optional)
        bot_token: New bot token (optional, will be encrypted)
        welcome_message: New welcome message (optional)
        completion_message: New completion message (optional)
        completion_media_id: New completion media ID (optional)
        completion_media_type: New completion media type (optional)
        already_completed_message: New already completed message (optional)

    Returns:
        Updated bot configuration

    Raises:
        ValueError: If bot is running, not found, or not owned by this admin
    """
    bot = await get_bot_config(admin_user_id)
    if not bot:
        raise ValueError("Bot not found or you don't have permission to access it")

    if bot["status"] == "running":
        raise ValueError("Cannot update bot while it is running. Stop the bot first.")

    updates = []
    values = []
    param_idx = 1

    if name is not None:
        updates.append(f"name = ${param_idx}")
        values.append(name)
        param_idx += 1

    if bot_token is not None:
        encrypted_token = cipher.encrypt(bot_token.encode()).decode()
        updates.append(f"bot_token_encrypted = ${param_idx}")
        values.append(encrypted_token)
        param_idx += 1

    if welcome_message is not None:
        updates.append(f"welcome_message = ${param_idx}")
        values.append(welcome_message)
        param_idx += 1

    if completion_message is not None:
        updates.append(f"completion_message = ${param_idx}")
        values.append(completion_message)
        param_idx += 1

    if completion_media_id is not None:
        updates.append(f"completion_media_id = ${param_idx}")
        values.append(completion_media_id)
        param_idx += 1

    if completion_media_type is not None:
        updates.append(f"completion_media_type = ${param_idx}")
        values.append(completion_media_type)
        param_idx += 1

    if already_completed_message is not None:
        updates.append(f"already_completed_message = ${param_idx}")
        values.append(already_completed_message)
        param_idx += 1

    if not updates:
        return bot

    updates.append(f"updated_at = ${param_idx}")
    values.append(datetime.utcnow())
    param_idx += 1

    values.append(bot["id"])

    query = f"UPDATE telegram_bots SET {', '.join(updates)} WHERE id = ${param_idx}"

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(query, *values)

    logger.info(f"Bot config updated: {bot['id']}")
    return await get_bot_config(admin_user_id)


async def delete_bot_config(admin_user_id: str) -> bool:
    """
    Delete bot configuration for specific admin user.

    Args:
        admin_user_id: Admin user ID

    Returns:
        True if deleted, False if not found

    Raises:
        ValueError: If bot is running or not owned by this admin
    """
    bot = await get_bot_config(admin_user_id)
    if not bot:
        return False

    if bot["status"] == "running":
        raise ValueError("Cannot delete bot while it is running. Stop the bot first.")

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM telegram_bots WHERE id = $1", bot["id"])

    logger.info(f"Bot config deleted: {bot['id']} by admin {admin_user_id}")
    return True


async def _load_questions_config(bot_id: str) -> List[dict]:
    """
    Load questions with options from database.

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
            SELECT id, question_text, question_order
            FROM bot_questions
            WHERE bot_id = $1
            ORDER BY question_order ASC
            """,
            bot_id
        )

        questions = []
        for q_row in questions_rows:
            # Get options for this question
            options_rows = await conn.fetch(
                """
                SELECT option_text, option_order
                FROM bot_question_options
                WHERE question_id = $1
                ORDER BY option_order ASC
                """,
                q_row["id"]
            )

            # Transform to Worker-compatible format
            questions.append({
                "id": q_row["id"],
                "question_text": q_row["question_text"],
                "order": q_row["question_order"],  # Rename to 'order'
                "options": [
                    {
                        "id": opt["option_text"],  # Use text as id
                        "text": opt["option_text"],  # Rename to 'text'
                        "order": opt["option_order"]  # Rename to 'order'
                    }
                    for opt in options_rows
                ]
            })

        return questions


async def _get_bot_encrypted_token(admin_user_id: str) -> Optional[str]:
    """Fetch the raw encrypted token for the admin's bot (for passing to Worker API)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT bot_token_encrypted FROM telegram_bots WHERE admin_user_id = $1",
            admin_user_id,
        )
        return row["bot_token_encrypted"] if row else None


async def start_bot_container(admin_user_id: str) -> dict:
    """
    Start bot via Telegram Worker API.

    Args:
        admin_user_id: Admin user ID

    Returns:
        Status dict with started_at

    Raises:
        ValueError: If bot not configured, already running, or not owned by admin
        Exception: If Worker API fails
    """
    bot = await get_bot_config(admin_user_id)
    if not bot:
        raise ValueError("No bot configured or you don't have permission to access it")

    if bot["status"] == "running":
        raise ValueError("Bot is already running")

    # Load questions config
    questions_config = await _load_questions_config(bot["id"])

    if not questions_config:
        raise ValueError("Cannot start bot without questions. Add questions first.")

    # Pre-flight: check Worker availability
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            health_resp = await client.get(f"{WORKER_URL}/worker/health")
            health_resp.raise_for_status()
    except Exception as e:
        raise ValueError(
            f"Telegram Worker недоступен. Убедитесь, что сервис запущен. ({e})"
        )

    # Load completion media file (if configured)
    completion_media_data = None
    if bot.get("completion_media_id") and bot.get("completion_media_type"):
        import base64
        from backend.app.services.material_service import get_material, get_material_file_path

        # Get material from DB
        material = await get_material(bot["completion_media_id"], admin_user_id)

        if not material:
            raise ValueError(
                f"Медиафайл (id={bot['completion_media_id']}) не найден. "
                "Загрузите файл заново или уберите медиа из настроек бота."
            )

        # Read file from disk
        file_path = get_material_file_path(
            bot["completion_media_id"],
            material["filename"],
            admin_user_id
        )

        logger.info(f"Looking for completion media file at: {file_path}")

        if not file_path.exists():
            raise ValueError(
                f"Файл медиа '{material['filename']}' не найден на диске. "
                "Загрузите файл заново."
            )

        # Check file size (Telegram API limit: 50 MB)
        file_size = file_path.stat().st_size
        if file_size > MAX_MEDIA_SIZE:
            raise ValueError(
                f"Файл '{material['filename']}' слишком большой "
                f"({file_size / 1024 / 1024:.1f} МБ). "
                f"Максимальный размер для Telegram: 50 МБ."
            )

        with open(file_path, "rb") as f:
            file_bytes = f.read()

        completion_media_data = {
            "filename": material["filename"],
            "content_base64": base64.b64encode(file_bytes).decode(),
            "mime_type": material.get("mime_type") or "application/octet-stream",
            "media_type": bot["completion_media_type"]
        }

        logger.info(
            f"Loaded completion media for bot {bot['id']}: {material['filename']} "
            f"({len(file_bytes)} bytes)"
        )

    logger.info(f"Starting bot {bot['id']} via Worker API")

    # Fetch encrypted token — send to Worker as-is so plain text never crosses the wire
    encrypted_token = await _get_bot_encrypted_token(admin_user_id)
    if not encrypted_token:
        raise ValueError("Bot token not found")

    # Call Worker API with retry (3 attempts, exponential backoff)
    request_payload = {
        "bot_id": bot["id"],
        "encrypted_token": encrypted_token,
        "questions": questions_config,
        "admin_user_id": admin_user_id,
        "welcome_message": bot.get("welcome_message", "Добро пожаловать! 👋"),
        "completion_message": bot.get("completion_message", "Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены."),
        "completion_media": completion_media_data,
        "already_completed_message": bot.get("already_completed_message", "Вы уже прошли опрос. Спасибо за участие! ✅")
    }

    max_attempts = 3
    last_error = None

    for attempt in range(1, max_attempts + 1):
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(
                    f"{WORKER_URL}/worker/bots/{bot['id']}",
                    json=request_payload,
                    headers=_worker_headers(),
                )
                response.raise_for_status()

            # Success — update status in DB
            now = datetime.utcnow()
            pool = await get_pool()
            async with pool.acquire() as conn:
                await conn.execute(
                    """
                    UPDATE telegram_bots
                    SET status = $1, started_at = $2, updated_at = $3, error_message = NULL
                    WHERE id = $4
                    """,
                    "running", now, now, bot["id"]
                )

            logger.info(f"Bot started successfully: {bot['id']}")

            return {
                "status": "running",
                "started_at": now.isoformat()
            }

        except httpx.HTTPStatusError as e:
            last_error = f"Worker API error: {e.response.status_code} - {e.response.text}"
            logger.error(f"Attempt {attempt}/{max_attempts}: {last_error}")
            # HTTP errors (4xx/5xx) - no point retrying 4xx
            if e.response.status_code < 500:
                break

        except (httpx.RequestError, Exception) as e:
            last_error = f"Failed to connect to Worker: {str(e)}"
            logger.error(f"Attempt {attempt}/{max_attempts}: {last_error}", exc_info=True)

        # Wait before retry (exponential backoff: 2s, 4s, 8s)
        if attempt < max_attempts:
            delay = 2 ** attempt
            logger.info(f"Retrying in {delay}s...")
            await asyncio.sleep(delay)

    # All attempts failed — update error in DB
    error_msg = last_error or "Unknown error starting bot"
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE telegram_bots SET status = $1, error_message = $2, updated_at = $3 WHERE id = $4",
            "error", error_msg, datetime.utcnow(), bot["id"]
        )

    raise ValueError(error_msg)


async def stop_bot_container(admin_user_id: str) -> dict:
    """
    Stop bot via Telegram Worker API.

    Args:
        admin_user_id: Admin user ID

    Returns:
        Status dict with stopped_at

    Raises:
        ValueError: If bot not configured, not running, or not owned by admin
    """
    bot = await get_bot_config(admin_user_id)
    if not bot:
        raise ValueError("No bot configured or you don't have permission to access it")

    if bot["status"] != "running":
        raise ValueError("Bot is not running")

    logger.info(f"Stopping bot {bot['id']} via Worker API")

    # Call Worker API to remove bot
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.delete(
                f"{WORKER_URL}/worker/bots/{bot['id']}",
                headers=_worker_headers(),
            )
            response.raise_for_status()

    except httpx.HTTPStatusError as e:
        logger.warning(f"Worker API error when stopping bot: {e.response.status_code}")
        # Continue to update DB even if Worker API fails

    except httpx.RequestError as e:
        logger.warning(f"Failed to connect to Worker when stopping: {e}")
        # Continue to update DB even if Worker is unreachable

    # Update status in DB
    now = datetime.utcnow()
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE telegram_bots
            SET status = $1, stopped_at = $2, updated_at = $3
            WHERE id = $4
            """,
            "stopped", now, now, bot["id"]
        )

    logger.info(f"Bot stopped: {bot['id']}")

    return {
        "status": "stopped",
        "stopped_at": now.isoformat()
    }


async def get_bot_status(admin_user_id: str) -> dict:
    """
    Get current bot status for specific admin user.
    Auto-corrects status when DB and Worker disagree.

    Args:
        admin_user_id: Admin user ID

    Returns:
        Status dict with bot info and Worker status
    """
    bot = await get_bot_config(admin_user_id)
    if not bot:
        return {"status": "not_configured"}

    # Check if bot is active in Worker
    worker_active = False
    worker_reachable = False
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                f"{WORKER_URL}/worker/bots",
                headers=_worker_headers(),
            )
            if response.status_code == 200:
                worker_reachable = True
                worker_data = response.json()
                worker_bots = worker_data.get("bots", [])
                worker_active = any(b["bot_id"] == bot["id"] for b in worker_bots)
    except Exception as e:
        logger.warning(f"Failed to check Worker status: {e}")

    # Reconcile status when DB and Worker disagree
    db_status = bot["status"]
    reconciled = False

    if worker_reachable:
        if worker_active and db_status in ("stopped", "error"):
            # Worker is running but DB says stopped/error → fix DB
            logger.warning(
                f"Status reconciliation: bot {bot['id']} active in Worker "
                f"but DB status is '{db_status}'. Updating to 'running'."
            )
            pool = await get_pool()
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE telegram_bots SET status = 'running', error_message = NULL, updated_at = $1 WHERE id = $2",
                    datetime.utcnow(), bot["id"]
                )
            db_status = "running"
            reconciled = True

        elif not worker_active and db_status == "running":
            # Worker doesn't have this bot but DB says running → mark error
            logger.warning(
                f"Status reconciliation: bot {bot['id']} not found in Worker "
                f"but DB status is 'running'. Updating to 'error'."
            )
            pool = await get_pool()
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE telegram_bots SET status = 'error', error_message = $1, updated_at = $2 WHERE id = $3",
                    "Бот не найден в Worker. Попробуйте перезапустить.",
                    datetime.utcnow(), bot["id"]
                )
            db_status = "error"
            bot["error_message"] = "Бот не найден в Worker. Попробуйте перезапустить."
            reconciled = True

    result = {
        "id": bot["id"],
        "name": bot["name"],
        "status": db_status,
        "worker_active": worker_active,
        "created_at": bot["created_at"].isoformat() if bot["created_at"] else None,
        "started_at": bot["started_at"].isoformat() if bot["started_at"] else None,
        "stopped_at": bot["stopped_at"].isoformat() if bot["stopped_at"] else None,
        "error_message": bot["error_message"]
    }

    return result
