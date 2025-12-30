"""Content plan service for database operations with PostgreSQL."""
import os
import uuid
from datetime import datetime, date
from typing import Optional, List
import asyncpg
import logging

logger = logging.getLogger(__name__)

# Reuse the same pool from expert_service
from backend.app.services.expert_service import get_pool


async def init_content_plan_table():
    """Initialize the content_plan_posts table if it doesn't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS content_plan_posts (
                    id VARCHAR(255) PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    text TEXT NOT NULL,
                    publish_date DATE NOT NULL,
                    expert_id VARCHAR(255) NOT NULL,
                    parent_post_id VARCHAR(255),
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
                                   WHERE table_name='content_plan_posts' AND column_name='parent_post_id') THEN
                        ALTER TABLE content_plan_posts ADD COLUMN parent_post_id VARCHAR(255);
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='content_plan_posts' AND column_name='user_id') THEN
                        ALTER TABLE content_plan_posts ADD COLUMN user_id VARCHAR(255);
                    END IF;
                END $$;
            """)

            # Create index on expert_id for faster queries
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_content_plan_posts_expert_id
                ON content_plan_posts(expert_id)
            """)

            # Create index on publish_date for calendar view
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_content_plan_posts_publish_date
                ON content_plan_posts(publish_date)
            """)

            # Create index on parent_post_id for faster queries
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_content_plan_posts_parent_post_id
                ON content_plan_posts(parent_post_id)
            """)

            # Create index on user_id for faster queries
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_content_plan_posts_user_id
                ON content_plan_posts(user_id)
            """)

            logger.info("Content plan posts table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing content plan table: {e}")
        raise


async def create_content_plan_post(
    title: str,
    text: str,
    publish_date: date,
    user_id: str,
    parent_post_id: Optional[str] = None
) -> dict:
    """Create a new content plan post."""
    post_id = str(uuid.uuid4())
    now = datetime.utcnow()
    # Use default expert_id - content plan is independent of experts
    default_expert_id = 'default'

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO content_plan_posts (id, title, text, publish_date, expert_id, parent_post_id, user_id, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                post_id, title, text, publish_date, default_expert_id, parent_post_id, user_id, now, now
            )

            # Fetch the created post
            row = await conn.fetchrow(
                "SELECT id, title, text, publish_date, expert_id, parent_post_id, user_id, created_at, updated_at FROM content_plan_posts WHERE id = $1",
                post_id
            )
            if row:
                return {
                    "id": row["id"],
                    "title": row["title"],
                    "text": row["text"],
                    "publish_date": row["publish_date"],
                    "expert_id": row["expert_id"],
                    "parent_post_id": row["parent_post_id"],
                    "user_id": row["user_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
        raise Exception("Failed to retrieve created post")
    except Exception as e:
        logger.error(f"Error creating content plan post: {e}")
        raise


async def get_content_plan_post(post_id: str, user_id: str) -> Optional[dict]:
    """Get a content plan post by ID for a specific user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, title, text, publish_date, expert_id, parent_post_id, user_id, created_at, updated_at FROM content_plan_posts WHERE id = $1 AND user_id = $2",
                post_id, user_id
            )
            if row:
                return {
                    "id": row["id"],
                    "title": row["title"],
                    "text": row["text"],
                    "publish_date": row["publish_date"],
                    "expert_id": row["expert_id"],
                    "parent_post_id": row["parent_post_id"],
                    "user_id": row["user_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting content plan post: {e}")
        raise


async def list_content_plan_posts(user_id: str) -> List[dict]:
    """List all content plan posts for a specific user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, title, text, publish_date, expert_id, parent_post_id, user_id, created_at, updated_at FROM content_plan_posts WHERE user_id = $1 ORDER BY publish_date ASC, created_at ASC",
                user_id
            )
            return [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "text": row["text"],
                    "publish_date": row["publish_date"],
                    "expert_id": row["expert_id"],
                    "parent_post_id": row["parent_post_id"],
                    "user_id": row["user_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing content plan posts: {e}")
        raise


async def update_content_plan_post(
    post_id: str,
    user_id: str,
    title: Optional[str] = None,
    text: Optional[str] = None,
    publish_date: Optional[date] = None,
    parent_post_id: Optional[str] = None,
    update_parent: bool = False
) -> Optional[dict]:
    """Update a content plan post."""
    now = datetime.utcnow()

    # Build update query dynamically
    updates = []
    params = []
    param_num = 1

    if title is not None:
        updates.append(f"title = ${param_num}")
        params.append(title)
        param_num += 1

    if text is not None:
        updates.append(f"text = ${param_num}")
        params.append(text)
        param_num += 1

    if publish_date is not None:
        updates.append(f"publish_date = ${param_num}")
        params.append(publish_date)
        param_num += 1

    # Update parent_post_id only if update_parent flag is True
    # This allows us to distinguish between "not provided" and "explicitly set to None"
    if update_parent:
        updates.append(f"parent_post_id = ${param_num}")
        params.append(parent_post_id)  # Can be None to remove connection
        param_num += 1

    if not updates:
        # No updates to make, just return the current post
        return await get_content_plan_post(post_id, user_id)

    updates.append(f"updated_at = ${param_num}")
    params.append(now)
    param_num += 1

    # Add post_id and user_id as last parameters
    params.append(post_id)
    params.append(user_id)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = f"UPDATE content_plan_posts SET {', '.join(updates)} WHERE id = ${param_num} AND user_id = ${param_num + 1}"
            await conn.execute(query, *params)

            # Return updated post
            return await get_content_plan_post(post_id, user_id)
    except Exception as e:
        logger.error(f"Error updating content plan post: {e}")
        raise


async def delete_content_plan_post(post_id: str, user_id: str) -> bool:
    """Delete a content plan post."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute("DELETE FROM content_plan_posts WHERE id = $1 AND user_id = $2", post_id, user_id)
            # result is a string like "DELETE 1", extract the number
            deleted_count = int(result.split()[-1]) if result else 0
            return deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting content plan post: {e}")
        raise

