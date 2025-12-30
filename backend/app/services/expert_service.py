"""Expert service for database operations with PostgreSQL."""
import os
import uuid
import json
from datetime import datetime
from typing import Optional, List, Dict
import asyncpg
import logging

logger = logging.getLogger(__name__)

# Database connection pool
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
    """Get or create database connection pool."""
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
        logger.info(f"PostgreSQL connection pool created: {config['host']}:{config['port']}/{config['database']}")
    return _pool


async def close_pool():
    """Close database connection pool."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
        logger.info("PostgreSQL connection pool closed")


async def init_database():
    """Initialize the database and create tables if they don't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS experts (
                    id VARCHAR(255) PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    description TEXT,
                    telegram VARCHAR(255),
                    youtube VARCHAR(500),
                    niche VARCHAR(255),
                    priority VARCHAR(50),
                    user_id VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # Add new columns if they don't exist (for existing databases)
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='experts' AND column_name='telegram') THEN
                        ALTER TABLE experts ADD COLUMN telegram VARCHAR(255);
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='experts' AND column_name='youtube') THEN
                        ALTER TABLE experts ADD COLUMN youtube VARCHAR(500);
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='experts' AND column_name='niche') THEN
                        ALTER TABLE experts ADD COLUMN niche VARCHAR(255);
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='experts' AND column_name='priority') THEN
                        ALTER TABLE experts ADD COLUMN priority VARCHAR(50);
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='experts' AND column_name='telegram_posts') THEN
                        ALTER TABLE experts ADD COLUMN telegram_posts TEXT;
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='experts' AND column_name='user_id') THEN
                        ALTER TABLE experts ADD COLUMN user_id VARCHAR(255);
                    END IF;
                END $$;
            """)

            # Create index on user_id for faster queries
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_experts_user_id ON experts(user_id)
            """)

            logger.info("Experts table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        raise


async def create_expert(
    name: str,
    user_id: str,
    description: Optional[str] = None,
    telegram: Optional[str] = None,
    youtube: Optional[str] = None,
    niche: Optional[str] = None,
    priority: Optional[str] = None
) -> dict:
    """Create a new expert."""
    expert_id = str(uuid.uuid4())
    now = datetime.utcnow()

    # Convert priority enum to string value if provided
    if priority is not None:
        priority_value = priority.value if hasattr(priority, 'value') else str(priority)
    else:
        priority_value = None

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO experts (id, name, description, telegram, youtube, niche, priority, user_id, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                """,
                expert_id, name, description, telegram, youtube, niche, priority_value, user_id, now, now
            )

            # Fetch the created expert
            row = await conn.fetchrow(
                "SELECT id, name, description, telegram, youtube, niche, priority, telegram_posts, user_id, created_at, updated_at FROM experts WHERE id = $1",
                expert_id
            )
            if row:
                return {
                    "id": row["id"],
                    "name": row["name"],
                    "description": row["description"],
                    "telegram": row["telegram"],
                    "youtube": row["youtube"],
                    "niche": row["niche"],
                    "priority": row["priority"],
                    "telegram_posts": row["telegram_posts"],
                    "user_id": row["user_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
        raise Exception("Failed to retrieve created expert")
    except Exception as e:
        logger.error(f"Error creating expert: {e}")
        raise


async def get_expert(expert_id: str, user_id: str) -> Optional[dict]:
    """Get an expert by ID for a specific user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, name, description, telegram, youtube, niche, priority, telegram_posts, user_id, created_at, updated_at FROM experts WHERE id = $1 AND user_id = $2",
                expert_id, user_id
            )
            if row:
                return {
                    "id": row["id"],
                    "name": row["name"],
                    "description": row["description"],
                    "telegram": row["telegram"],
                    "youtube": row["youtube"],
                    "niche": row["niche"],
                    "priority": row["priority"],
                    "telegram_posts": row["telegram_posts"],
                    "user_id": row["user_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting expert: {e}")
        raise


async def list_experts(user_id: str) -> List[dict]:
    """List all experts for a specific user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, name, description, telegram, youtube, niche, priority, telegram_posts, user_id, created_at, updated_at FROM experts WHERE user_id = $1 ORDER BY created_at DESC",
                user_id
            )
            return [
                {
                    "id": row["id"],
                    "name": row["name"],
                    "description": row["description"],
                    "telegram": row["telegram"],
                    "youtube": row["youtube"],
                    "niche": row["niche"],
                    "priority": row["priority"],
                    "telegram_posts": row["telegram_posts"],
                    "user_id": row["user_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing experts: {e}")
        raise


async def update_expert(
    expert_id: str,
    user_id: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    telegram: Optional[str] = None,
    youtube: Optional[str] = None,
    niche: Optional[str] = None,
    priority: Optional[str] = None
) -> Optional[dict]:
    """Update an expert."""
    now = datetime.utcnow()

    # Build update query dynamically
    updates = []
    params = []
    param_num = 1

    if name is not None:
        updates.append(f"name = ${param_num}")
        params.append(name)
        param_num += 1

    if description is not None:
        updates.append(f"description = ${param_num}")
        params.append(description)
        param_num += 1

    if telegram is not None:
        updates.append(f"telegram = ${param_num}")
        params.append(telegram)
        param_num += 1

    if youtube is not None:
        updates.append(f"youtube = ${param_num}")
        params.append(youtube)
        param_num += 1

    if niche is not None:
        updates.append(f"niche = ${param_num}")
        params.append(niche)
        param_num += 1

    if priority is not None:
        # Convert priority enum to string value if provided
        priority_value = priority.value if hasattr(priority, 'value') else str(priority)
        updates.append(f"priority = ${param_num}")
        params.append(priority_value)
        param_num += 1

    if not updates:
        # No updates to make, just return the current expert
        return await get_expert(expert_id, user_id)

    updates.append(f"updated_at = ${param_num}")
    params.append(now)
    param_num += 1

    # Add expert_id and user_id as last parameters
    params.append(expert_id)
    params.append(user_id)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = f"UPDATE experts SET {', '.join(updates)} WHERE id = ${param_num} AND user_id = ${param_num + 1}"
            await conn.execute(query, *params)

            # Return updated expert
            return await get_expert(expert_id, user_id)
    except Exception as e:
        logger.error(f"Error updating expert: {e}")
        raise


async def delete_expert(expert_id: str, user_id: str) -> bool:
    """Delete an expert."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute("DELETE FROM experts WHERE id = $1 AND user_id = $2", expert_id, user_id)
            # result is a string like "DELETE 1", extract the number
            deleted_count = int(result.split()[-1]) if result else 0
            return deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting expert: {e}")
        raise


async def update_expert_telegram_posts(expert_id: str, user_id: str, posts: List[Dict]) -> Optional[dict]:
    """
    Update telegram_posts field for an expert.

    Args:
        expert_id: Expert ID
        user_id: User ID
        posts: List of post dictionaries with 'text', 'date', and 'id' keys

    Returns:
        Updated expert dictionary or None if expert not found
    """
    now = datetime.utcnow()

    # Convert posts list to JSON string
    try:
        posts_json = json.dumps(posts, ensure_ascii=False)
    except (TypeError, ValueError) as e:
        logger.error(f"Error serializing posts to JSON: {e}")
        raise ValueError(f"Failed to serialize posts: {str(e)}")

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Update telegram_posts and updated_at
            await conn.execute(
                """
                UPDATE experts
                SET telegram_posts = $1, updated_at = $2
                WHERE id = $3 AND user_id = $4
                """,
                posts_json, now, expert_id, user_id
            )

            # Return updated expert
            return await get_expert(expert_id, user_id)
    except Exception as e:
        logger.error(f"Error updating expert telegram posts: {e}")
        raise

