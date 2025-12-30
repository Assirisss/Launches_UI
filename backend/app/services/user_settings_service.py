"""User settings service for storing per-user configuration."""
import os
import asyncpg
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Пул подключений к PostgreSQL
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
        logger.info(f"PostgreSQL connection pool created for user_settings: {config['host']}:{config['port']}/{config['database']}")

    return _pool


async def init_db():
    """Initialize database table for user settings."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Создаем таблицу user_settings
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                id SERIAL PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                setting_key VARCHAR(255) NOT NULL,
                setting_value JSONB NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, setting_key)
            )
        """)

        # Создаем индекс для быстрого поиска
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_settings_user_id
            ON user_settings(user_id)
        """)

        logger.info("User settings table initialized")


async def get_user_setting(user_id: str, setting_key: str) -> Optional[Dict[str, Any]]:
    """
    Get user setting by key.

    Args:
        user_id: User ID
        setting_key: Setting key (e.g., 'post_writer', 'objection_handler')

    Returns:
        Setting value as dict or None if not found
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT setting_value
                FROM user_settings
                WHERE user_id = $1 AND setting_key = $2
                """,
                user_id, setting_key
            )

            if row:
                return json.loads(row['setting_value']) if isinstance(row['setting_value'], str) else row['setting_value']
            return None
    except Exception as e:
        logger.error(f"Error getting user setting: {e}", exc_info=True)
        return None


async def save_user_setting(user_id: str, setting_key: str, setting_value: Dict[str, Any]) -> bool:
    """
    Save or update user setting.

    Args:
        user_id: User ID
        setting_key: Setting key (e.g., 'post_writer', 'objection_handler')
        setting_value: Setting value as dict

    Returns:
        True if successful, False otherwise
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Используем INSERT ... ON CONFLICT для upsert
            await conn.execute(
                """
                INSERT INTO user_settings (user_id, setting_key, setting_value, updated_at)
                VALUES ($1, $2, $3, CURRENT_TIMESTAMP)
                ON CONFLICT (user_id, setting_key)
                DO UPDATE SET
                    setting_value = EXCLUDED.setting_value,
                    updated_at = CURRENT_TIMESTAMP
                """,
                user_id, setting_key, json.dumps(setting_value)
            )

            logger.info(f"Saved setting {setting_key} for user {user_id}")
            return True
    except Exception as e:
        logger.error(f"Error saving user setting: {e}", exc_info=True)
        return False


async def get_all_user_settings(user_id: str) -> Dict[str, Any]:
    """
    Get all settings for a user.

    Args:
        user_id: User ID

    Returns:
        Dict of all user settings, keyed by setting_key
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT setting_key, setting_value
                FROM user_settings
                WHERE user_id = $1
                """,
                user_id
            )

            result = {}
            for row in rows:
                value = row['setting_value']
                result[row['setting_key']] = json.loads(value) if isinstance(value, str) else value

            return result
    except Exception as e:
        logger.error(f"Error getting all user settings: {e}", exc_info=True)
        return {}


async def delete_user_setting(user_id: str, setting_key: str) -> bool:
    """
    Delete a user setting.

    Args:
        user_id: User ID
        setting_key: Setting key to delete

    Returns:
        True if successful, False otherwise
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """
                DELETE FROM user_settings
                WHERE user_id = $1 AND setting_key = $2
                """,
                user_id, setting_key
            )

            logger.info(f"Deleted setting {setting_key} for user {user_id}")
            return True
    except Exception as e:
        logger.error(f"Error deleting user setting: {e}", exc_info=True)
        return False
