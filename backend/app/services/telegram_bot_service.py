"""Telegram bot management service."""
import os
import uuid
import json
import docker
import logging
from datetime import datetime
from typing import Optional, Dict, List
from cryptography.fernet import Fernet

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)

# Encryption key for bot tokens (must be in .env: BOT_TOKEN_ENCRYPTION_KEY)
ENCRYPTION_KEY = os.getenv("BOT_TOKEN_ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    logger.warning("BOT_TOKEN_ENCRYPTION_KEY not found in environment, generating temporary key")
    ENCRYPTION_KEY = Fernet.generate_key().decode()

cipher = Fernet(ENCRYPTION_KEY.encode())

# Docker client
try:
    docker_client = docker.from_env()
    # Test connection
    docker_client.ping()
    logger.info("Docker client initialized successfully")
except docker.errors.DockerException as e:
    logger.error(f"Failed to initialize Docker client: {e}")
    logger.error("Make sure Docker is running and Docker socket is mounted: /var/run/docker.sock")
    docker_client = None
except Exception as e:
    logger.error(f"Failed to initialize Docker client: {e}")
    logger.error("Make sure Docker is running and Docker socket is mounted: /var/run/docker.sock")
    docker_client = None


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

            logger.info("Telegram bot tables initialized successfully")

    except Exception as e:
        logger.error(f"Error initializing telegram bot tables: {e}", exc_info=True)
        raise


async def create_bot_config(
    name: str,
    bot_token: str,
    admin_user_id: str
) -> dict:
    """
    Create bot configuration.

    Args:
        name: Bot name
        bot_token: Bot token from @BotFather (plain text)
        admin_user_id: Admin user ID who creates the bot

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
            (id, name, bot_token_encrypted, admin_user_id, status, created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            bot_id, name, encrypted_token, admin_user_id, "stopped", now, now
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
    bot_token: Optional[str] = None
) -> dict:
    """
    Update bot configuration for specific admin user.

    Args:
        admin_user_id: Admin user ID
        name: New bot name (optional)
        bot_token: New bot token (optional, will be encrypted)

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
            question = dict(q_row)

            # Get options for this question
            options_rows = await conn.fetch(
                """
                SELECT option_text, option_order
                FROM bot_question_options
                WHERE question_id = $1
                ORDER BY option_order ASC
                """,
                question["id"]
            )

            question["options"] = [dict(opt) for opt in options_rows]
            questions.append(question)

        return questions


def _get_docker_network_name() -> str:
    """
    Get Docker network name from current container or environment.
    
    Returns:
        Network name (with project prefix if in docker-compose)
    """
    if docker_client is None:
        return "launches-network"
    
    # Try to get network from current container (launches-ui)
    # Method 1: Try by known container names
    container_names_to_try = ["launches-ui", "launches_ui-launches-ui"]
    
    # Also try by HOSTNAME (container ID)
    hostname = os.getenv("HOSTNAME", "")
    if hostname:
        container_names_to_try.insert(0, hostname)
    
    for container_name in container_names_to_try:
        try:
            current_container = docker_client.containers.get(container_name)
            networks = current_container.attrs.get("NetworkSettings", {}).get("Networks", {})
            if networks:
                # Get first network name (usually the main one)
                network_name = list(networks.keys())[0]
                logger.info(f"Using network from container '{container_name}': {network_name}")
                return network_name
        except docker.errors.NotFound:
            continue
        except Exception as e:
            logger.debug(f"Could not get network from container '{container_name}': {e}")
            continue
    
    # Method 2: Try to find network by pattern
    try:
        networks = docker_client.networks.list()
        for network in networks:
            # Look for network containing "launches" and "network"
            if "launches" in network.name.lower() and "network" in network.name.lower():
                logger.info(f"Found network by pattern: {network.name}")
                return network.name
    except Exception as e:
        logger.warning(f"Could not find network by pattern: {e}")
    
    # Last fallback: use default name
    default_network = "launches-network"
    logger.warning(f"Using default network name: {default_network}")
    return default_network


async def start_bot_container(admin_user_id: str) -> dict:
    """
    Start bot in separate Docker container for specific admin user.

    Args:
        admin_user_id: Admin user ID

    Returns:
        Status dict with container_id and started_at

    Raises:
        ValueError: If bot not configured, already running, not owned by admin, or Docker unavailable
        Exception: If container fails to start
    """
    if docker_client is None:
        raise ValueError("Docker client not available")

    bot = await get_bot_config(admin_user_id, decrypt_token=True)
    if not bot:
        raise ValueError("No bot configured or you don't have permission to access it")

    if bot["status"] == "running":
        raise ValueError("Bot is already running")

    # Container name for this bot
    container_name = f"telegram-bot-{bot['id']}"

    # Clean up any existing containers with this name or ID
    # Method 1: Remove by container_id from DB
    if bot["container_id"]:
        try:
            container = docker_client.containers.get(bot["container_id"])
            logger.info(f"Stopping existing container by ID: {bot['container_id']}")
            if container.status == "running":
                container.stop(timeout=10)
            container.remove()
        except docker.errors.NotFound:
            pass
        except Exception as e:
            logger.warning(f"Error cleaning up container by ID: {e}")

    # Method 2: Remove by container name (in case name exists but ID doesn't match)
    try:
        existing_container = docker_client.containers.get(container_name)
        logger.info(f"Found existing container with name '{container_name}', removing it")
        if existing_container.status == "running":
            existing_container.stop(timeout=10)
        existing_container.remove()
    except docker.errors.NotFound:
        pass
    except Exception as e:
        logger.warning(f"Error cleaning up container by name: {e}")

    # Load questions config
    questions_config = await _load_questions_config(bot["id"])

    if not questions_config:
        raise ValueError("Cannot start bot without questions. Add questions first.")

    # Get network name dynamically
    network_name = _get_docker_network_name()
    logger.info(f"Starting bot container '{container_name}' in network: {network_name}")

    # Start new container
    try:
        container = docker_client.containers.run(
            image="telegram-bot:latest",
            name=container_name,
            detach=True,
            network=network_name,  # Use dynamically detected network
            environment={
                "BOT_TOKEN": bot["bot_token"],
                "BOT_ID": bot["id"],
                "POSTGRES_HOST": os.getenv("POSTGRES_HOST", "postgres"),
                "POSTGRES_PORT": os.getenv("POSTGRES_PORT", "5432"),
                "POSTGRES_USER": os.getenv("POSTGRES_USER"),
                "POSTGRES_PASSWORD": os.getenv("POSTGRES_PASSWORD"),
                "POSTGRES_DB": os.getenv("POSTGRES_DB"),
                "QUESTIONS_CONFIG": json.dumps(questions_config, ensure_ascii=False)
            },
            restart_policy={"Name": "unless-stopped"},
            labels={
                "launches.bot.id": bot["id"],
                "launches.component": "telegram-bot"
            }
        )

        # Update status in DB
        now = datetime.utcnow()
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE telegram_bots
                SET status = $1, container_id = $2, started_at = $3,
                    updated_at = $4, error_message = NULL
                WHERE id = $5
                """,
                "running", container.id, now, now, bot["id"]
            )

        logger.info(f"Bot container started: {container.id}")

        return {
            "status": "running",
            "container_id": container.id,
            "started_at": now.isoformat()
        }

    except docker.errors.ImageNotFound:
        error_msg = "Docker image 'telegram-bot:latest' not found. Build it first with: cd telegram_bot && docker build -t telegram-bot:latest ."
        logger.error(error_msg)

        # Update error in DB
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE telegram_bots SET status = $1, error_message = $2, updated_at = $3 WHERE id = $4",
                "error", error_msg, datetime.utcnow(), bot["id"]
            )

        raise ValueError(error_msg)

    except Exception as e:
        error_msg = f"Failed to start bot container: {str(e)}"
        logger.error(error_msg, exc_info=True)

        # Update error in DB
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE telegram_bots SET status = $1, error_message = $2, updated_at = $3 WHERE id = $4",
                "error", error_msg, datetime.utcnow(), bot["id"]
            )

        raise


async def stop_bot_container(admin_user_id: str) -> dict:
    """
    Stop and remove bot container for specific admin user.

    Args:
        admin_user_id: Admin user ID

    Returns:
        Status dict with stopped_at

    Raises:
        ValueError: If bot not configured, not running, not owned by admin, or Docker unavailable
    """
    if docker_client is None:
        raise ValueError("Docker client not available")

    bot = await get_bot_config(admin_user_id)
    if not bot:
        raise ValueError("No bot configured or you don't have permission to access it")

    if bot["status"] != "running":
        raise ValueError("Bot is not running")

    # Stop container
    try:
        container = docker_client.containers.get(bot["container_id"])
        logger.info(f"Stopping container: {bot['container_id']}")
        container.stop(timeout=10)
        container.remove()
    except docker.errors.NotFound:
        logger.warning(f"Container {bot['container_id']} not found")
    except Exception as e:
        logger.error(f"Error stopping container: {e}", exc_info=True)

    # Update status
    now = datetime.utcnow()
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE telegram_bots
            SET status = $1, stopped_at = $2, updated_at = $3, container_id = NULL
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

    Args:
        admin_user_id: Admin user ID

    Returns:
        Status dict with bot info and container status
    """
    bot = await get_bot_config(admin_user_id)
    if not bot:
        return {"status": "not_configured"}

    result = {
        "id": bot["id"],
        "name": bot["name"],
        "status": bot["status"],
        "created_at": bot["created_at"].isoformat() if bot["created_at"] else None,
        "started_at": bot["started_at"].isoformat() if bot["started_at"] else None,
        "stopped_at": bot["stopped_at"].isoformat() if bot["stopped_at"] else None,
        "error_message": bot["error_message"]
    }

    # Check actual container status if running
    if bot["status"] == "running" and bot["container_id"] and docker_client:
        try:
            container = docker_client.containers.get(bot["container_id"])
            result["container_status"] = container.status
            result["container_running"] = container.status == "running"
        except docker.errors.NotFound:
            result["container_status"] = "not_found"
            result["container_running"] = False

            # Update status in DB
            pool = await get_pool()
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE telegram_bots SET status = $1, error_message = $2, updated_at = $3 WHERE id = $4",
                    "error", "Container not found", datetime.utcnow(), bot["id"]
                )

    return result
