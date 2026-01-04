"""System prompts service for storing admin-configured default prompts."""
import os
import asyncpg
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Пул подключений к PostgreSQL (переиспользуем из user_settings_service)
_pool: Optional[asyncpg.Pool] = None


def get_db_config():
    """Get database configuration from environment variables."""
    return {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "user": os.getenv("POSTGRES_USER", "launches_user"),
        "password": os.getenv("POSTGRES_PASSWORD", "launches_password"),
        "database": os.getenv("POSTGRES_DB", "launches_db"),
    }


async def get_pool() -> asyncpg.Pool:
    """Get or create PostgreSQL connection pool."""
    global _pool
    if _pool is None:
        config = get_db_config()
        _pool = await asyncpg.create_pool(
            host=config["host"],
            port=config["port"],
            user=config["user"],
            password=config["password"],
            database=config["database"],
            min_size=1,
            max_size=10,
        )
        logger.info(f"PostgreSQL connection pool created for system_prompts: {config['host']}:{config['port']}/{config['database']}")

    return _pool


async def init_db():
    """Initialize database table for system prompts."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Создаем таблицу system_prompts
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS system_prompts (
                id SERIAL PRIMARY KEY,
                block_name VARCHAR(255) NOT NULL UNIQUE,
                prompt_data JSONB NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Создаем индекс для быстрого поиска
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_system_prompts_block_name
            ON system_prompts(block_name)
        """)

        logger.info("System prompts table initialized")


async def get_system_prompt(block_name: str) -> Optional[Dict[str, Any]]:
    """
    Get system prompt configuration for a specific block.

    Args:
        block_name: Block name (e.g., 'offer', 'post_writer', 'objection_handler')

    Returns:
        Prompt configuration as dict or None if not found
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT prompt_data
                FROM system_prompts
                WHERE block_name = $1
                """,
                block_name
            )

            if row:
                return json.loads(row['prompt_data']) if isinstance(row['prompt_data'], str) else row['prompt_data']
            return None
    except Exception as e:
        logger.error(f"Error getting system prompt for block {block_name}: {e}", exc_info=True)
        return None


async def save_system_prompt(block_name: str, prompt_data: Dict[str, Any]) -> bool:
    """
    Save or update system prompt configuration for a block.

    Args:
        block_name: Block name (e.g., 'offer', 'post_writer', 'objection_handler')
        prompt_data: Prompt configuration as dict

    Returns:
        True if successful, False otherwise
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Используем INSERT ... ON CONFLICT для upsert
            await conn.execute(
                """
                INSERT INTO system_prompts (block_name, prompt_data, updated_at)
                VALUES ($1, $2, CURRENT_TIMESTAMP)
                ON CONFLICT (block_name)
                DO UPDATE SET
                    prompt_data = EXCLUDED.prompt_data,
                    updated_at = CURRENT_TIMESTAMP
                """,
                block_name, json.dumps(prompt_data)
            )

            logger.info(f"Saved system prompt for block {block_name}")
            return True
    except Exception as e:
        logger.error(f"Error saving system prompt for block {block_name}: {e}", exc_info=True)
        return False


async def get_all_system_prompts() -> Dict[str, Any]:
    """
    Get all system prompt configurations.

    Returns:
        Dict of all system prompts, keyed by block_name
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT block_name, prompt_data
                FROM system_prompts
                """
            )

            result = {}
            for row in rows:
                value = row['prompt_data']
                result[row['block_name']] = json.loads(value) if isinstance(value, str) else value

            return result
    except Exception as e:
        logger.error(f"Error getting all system prompts: {e}", exc_info=True)
        return {}


async def delete_system_prompt(block_name: str) -> bool:
    """
    Delete system prompt configuration for a block.

    Args:
        block_name: Block name to delete

    Returns:
        True if successful, False otherwise
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                DELETE FROM system_prompts
                WHERE block_name = $1
                """,
                block_name
            )

            logger.info(f"Deleted system prompt for block {block_name}")
            return True
    except Exception as e:
        logger.error(f"Error deleting system prompt for block {block_name}: {e}", exc_info=True)
        return False
