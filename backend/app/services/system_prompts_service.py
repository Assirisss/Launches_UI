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


async def get_system_prompt(block_name: str, group_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Get system prompt configuration for a specific block.
    If group_id is provided, first looks for group-specific prompt,
    then falls back to global prompt (group_id IS NULL).

    Args:
        block_name: Block name (e.g., 'offer', 'post_writer', 'objection_handler')
        group_id: Optional group ID for group-scoped prompts

    Returns:
        Prompt configuration as dict or None if not found
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # If group_id provided, try group-specific first
            if group_id:
                row = await conn.fetchrow(
                    """
                    SELECT prompt_data
                    FROM system_prompts
                    WHERE block_name = $1 AND group_id = $2
                    """,
                    block_name, group_id
                )
                if row:
                    return json.loads(row['prompt_data']) if isinstance(row['prompt_data'], str) else row['prompt_data']

            # Fallback to global prompt
            row = await conn.fetchrow(
                """
                SELECT prompt_data
                FROM system_prompts
                WHERE block_name = $1 AND group_id IS NULL
                """,
                block_name
            )

            if row:
                return json.loads(row['prompt_data']) if isinstance(row['prompt_data'], str) else row['prompt_data']
            return None
    except Exception as e:
        logger.error(f"Error getting system prompt for block {block_name}: {e}", exc_info=True)
        return None


async def save_system_prompt(block_name: str, prompt_data: Dict[str, Any], group_id: Optional[str] = None) -> bool:
    """
    Save or update system prompt configuration for a block.

    Args:
        block_name: Block name (e.g., 'offer', 'post_writer', 'objection_handler')
        prompt_data: Prompt configuration as dict
        group_id: Optional group ID for group-scoped prompts

    Returns:
        True if successful, False otherwise
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Use the unique index on (block_name, COALESCE(group_id, '__global__'))
            # Check if row exists first, then insert or update
            if group_id:
                existing = await conn.fetchrow(
                    "SELECT id FROM system_prompts WHERE block_name = $1 AND group_id = $2",
                    block_name, group_id
                )
            else:
                existing = await conn.fetchrow(
                    "SELECT id FROM system_prompts WHERE block_name = $1 AND group_id IS NULL",
                    block_name
                )

            if existing:
                if group_id:
                    await conn.execute(
                        """
                        UPDATE system_prompts SET prompt_data = $1, updated_at = CURRENT_TIMESTAMP
                        WHERE block_name = $2 AND group_id = $3
                        """,
                        json.dumps(prompt_data), block_name, group_id
                    )
                else:
                    await conn.execute(
                        """
                        UPDATE system_prompts SET prompt_data = $1, updated_at = CURRENT_TIMESTAMP
                        WHERE block_name = $2 AND group_id IS NULL
                        """,
                        json.dumps(prompt_data), block_name
                    )
            else:
                await conn.execute(
                    """
                    INSERT INTO system_prompts (block_name, prompt_data, group_id, updated_at)
                    VALUES ($1, $2, $3, CURRENT_TIMESTAMP)
                    """,
                    block_name, json.dumps(prompt_data), group_id
                )

            logger.info(f"Saved system prompt for block {block_name} (group_id={group_id})")
            return True
    except Exception as e:
        logger.error(f"Error saving system prompt for block {block_name}: {e}", exc_info=True)
        return False


async def get_all_system_prompts(group_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Get all system prompt configurations.
    Returns group-specific prompts merged with global fallbacks.
    Group-specific prompts take priority over global ones.

    Args:
        group_id: Optional group ID for group-scoped prompts

    Returns:
        Dict of all system prompts, keyed by block_name
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # First get global prompts
            rows = await conn.fetch(
                """
                SELECT block_name, prompt_data
                FROM system_prompts
                WHERE group_id IS NULL
                """
            )

            result = {}
            for row in rows:
                value = row['prompt_data']
                result[row['block_name']] = json.loads(value) if isinstance(value, str) else value

            # Override with group-specific prompts if group_id provided
            if group_id:
                group_rows = await conn.fetch(
                    """
                    SELECT block_name, prompt_data
                    FROM system_prompts
                    WHERE group_id = $1
                    """,
                    group_id
                )
                for row in group_rows:
                    value = row['prompt_data']
                    result[row['block_name']] = json.loads(value) if isinstance(value, str) else value

            return result
    except Exception as e:
        logger.error(f"Error getting all system prompts: {e}", exc_info=True)
        return {}


async def delete_system_prompt(block_name: str, group_id: Optional[str] = None) -> bool:
    """
    Delete system prompt configuration for a block.
    If group_id is provided, deletes only the group-specific prompt.

    Args:
        block_name: Block name to delete
        group_id: Optional group ID

    Returns:
        True if successful, False otherwise
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if group_id:
                await conn.execute(
                    """
                    DELETE FROM system_prompts
                    WHERE block_name = $1 AND group_id = $2
                    """,
                    block_name, group_id
                )
            else:
                await conn.execute(
                    """
                    DELETE FROM system_prompts
                    WHERE block_name = $1 AND group_id IS NULL
                    """,
                    block_name
                )

            logger.info(f"Deleted system prompt for block {block_name} (group_id={group_id})")
            return True
    except Exception as e:
        logger.error(f"Error deleting system prompt for block {block_name}: {e}", exc_info=True)
        return False
