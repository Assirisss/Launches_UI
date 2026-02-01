"""Auto-search channels service for database operations with PostgreSQL."""
import os
import uuid
from datetime import datetime
from typing import Optional, List, Dict
import asyncpg
import logging

logger = logging.getLogger(__name__)

# Reuse the same pool from expert_service
from backend.app.services.expert_service import get_pool


async def init_auto_search_table():
    """Initialize the auto_search_channels table if it doesn't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS auto_search_channels (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    channel VARCHAR(255) NOT NULL,
                    title VARCHAR(500),
                    description TEXT,
                    subscribers INTEGER,
                    last_post_views INTEGER,
                    last_post_date TIMESTAMP,
                    engagement DECIMAL(5,2),
                    source VARCHAR(50) NOT NULL DEFAULT 'seed',
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL,
                    CONSTRAINT unique_user_channel UNIQUE (user_id, channel)
                )
            """)
            
            # Add columns if they don't exist (for existing databases)
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='auto_search_channels' AND column_name='engagement') THEN
                        ALTER TABLE auto_search_channels ADD COLUMN engagement DECIMAL(5,2);
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='auto_search_channels' AND column_name='description') THEN
                        ALTER TABLE auto_search_channels ADD COLUMN description TEXT;
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='auto_search_channels' AND column_name='last_post_date') THEN
                        ALTER TABLE auto_search_channels ADD COLUMN last_post_date TIMESTAMP;
                    END IF;
                END $$;
            """)

            # Create index on user_id for faster queries
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_search_channels_user_id
                ON auto_search_channels(user_id)
            """)

            # Create index on channel for faster lookups
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_search_channels_channel
                ON auto_search_channels(channel)
            """)

            # Add new columns for hierarchical scanning (idempotent migration)
            await conn.execute("""
                DO $$
                BEGIN
                    -- parent_id: reference to parent channel
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='auto_search_channels' AND column_name='parent_id') THEN
                        ALTER TABLE auto_search_channels ADD COLUMN parent_id VARCHAR(255);
                    END IF;

                    -- depth: nesting level (0=seed, 1=first level, etc.)
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='auto_search_channels' AND column_name='depth') THEN
                        ALTER TABLE auto_search_channels ADD COLUMN depth INTEGER DEFAULT 0;
                    END IF;

                    -- is_scanned: flag that similar channels have been fetched
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='auto_search_channels' AND column_name='is_scanned') THEN
                        ALTER TABLE auto_search_channels ADD COLUMN is_scanned BOOLEAN DEFAULT FALSE;
                    END IF;
                END $$;
            """)

            # Update existing records to set default values
            await conn.execute("""
                UPDATE auto_search_channels
                SET depth = 0, parent_id = NULL, is_scanned = FALSE
                WHERE depth IS NULL AND source = 'seed'
            """)

            await conn.execute("""
                UPDATE auto_search_channels
                SET depth = 1, is_scanned = FALSE
                WHERE depth IS NULL AND source = 'discovered'
            """)

            # Create indexes for new columns
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_search_parent_id
                ON auto_search_channels(parent_id)
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_search_depth
                ON auto_search_channels(depth)
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_search_is_scanned
                ON auto_search_channels(is_scanned)
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_search_user_scanned
                ON auto_search_channels(user_id, is_scanned)
            """)

            # Foreign key for parent_id (optional, with cascade delete)
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.table_constraints
                        WHERE constraint_name = 'fk_parent_channel'
                    ) THEN
                        ALTER TABLE auto_search_channels
                        ADD CONSTRAINT fk_parent_channel
                        FOREIGN KEY (parent_id) REFERENCES auto_search_channels(id)
                        ON DELETE CASCADE;
                    END IF;
                END $$;
            """)

            logger.info("Auto-search channels table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing auto-search channels table: {e}")
        raise


async def list_channels(user_id: str) -> List[Dict]:
    """
    List all channels for a specific user.
    
    Args:
        user_id: User ID
        
    Returns:
        List of channel dictionaries
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, is_scanned, created_at, updated_at
                FROM auto_search_channels
                WHERE user_id = $1
                ORDER BY created_at DESC
                """,
                user_id
            )
            return [
                {
                    "id": row["id"],
                    "user_id": row["user_id"],
                    "channel": row["channel"],
                    "title": row["title"],
                    "description": row["description"],
                    "subscribers": row["subscribers"],
                    "last_post_views": row["last_post_views"],
                    "last_post_date": row["last_post_date"],
                    "engagement": float(row["engagement"]) if row["engagement"] is not None else None,
                    "source": row["source"],
                    "parent_id": row["parent_id"],
                    "depth": row["depth"],
                    "is_scanned": row["is_scanned"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing channels: {e}")
        raise


async def upsert_channel(
    user_id: str,
    channel: str,
    title: Optional[str] = None,
    description: Optional[str] = None,
    subscribers: Optional[int] = None,
    last_post_views: Optional[int] = None,
    last_post_date: Optional[datetime] = None,
    engagement: Optional[float] = None,
    source: str = "seed",
    parent_id: Optional[str] = None,
    depth: int = 0
) -> Dict:
    """
    Insert or update a channel for a user.

    Args:
        user_id: User ID
        channel: Channel username (without @)
        title: Channel title
        description: Channel description
        subscribers: Number of subscribers
        last_post_views: Number of views on last post
        last_post_date: Date of last post
        engagement: Engagement percentage (reactions/views * 100)
        source: Source of channel ('seed' or 'discovered')
        parent_id: Parent channel ID (for hierarchy)
        depth: Nesting level (0=seed, 1=first level, etc.)

    Returns:
        Channel dictionary with 'is_new' field indicating if it was inserted (True) or updated (False)
    """
    channel_id = str(uuid.uuid4())
    now = datetime.utcnow()

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Check if channel already exists
            existing = await conn.fetchrow(
                "SELECT id FROM auto_search_channels WHERE user_id = $1 AND channel = $2",
                user_id, channel
            )
            is_new = existing is None

            # Use INSERT ... ON CONFLICT to upsert
            await conn.execute(
                """
                INSERT INTO auto_search_channels (id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, is_scanned, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
                ON CONFLICT (user_id, channel)
                DO UPDATE SET
                    title = COALESCE(EXCLUDED.title, auto_search_channels.title),
                    description = COALESCE(EXCLUDED.description, auto_search_channels.description),
                    subscribers = COALESCE(EXCLUDED.subscribers, auto_search_channels.subscribers),
                    last_post_views = COALESCE(EXCLUDED.last_post_views, auto_search_channels.last_post_views),
                    last_post_date = COALESCE(EXCLUDED.last_post_date, auto_search_channels.last_post_date),
                    engagement = EXCLUDED.engagement,
                    source = auto_search_channels.source,
                    parent_id = COALESCE(auto_search_channels.parent_id, EXCLUDED.parent_id),
                    depth = COALESCE(auto_search_channels.depth, EXCLUDED.depth),
                    updated_at = EXCLUDED.updated_at
                """,
                channel_id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, False, now, now
            )

            # Fetch the created/updated channel
            row = await conn.fetchrow(
                "SELECT id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, is_scanned, created_at, updated_at FROM auto_search_channels WHERE user_id = $1 AND channel = $2",
                user_id, channel
            )

            if row:
                return {
                    "id": row["id"],
                    "user_id": row["user_id"],
                    "channel": row["channel"],
                    "title": row["title"],
                    "description": row["description"],
                    "subscribers": row["subscribers"],
                    "last_post_views": row["last_post_views"],
                    "last_post_date": row["last_post_date"],
                    "engagement": float(row["engagement"]) if row["engagement"] is not None else None,
                    "source": row["source"],
                    "parent_id": row["parent_id"],
                    "depth": row["depth"],
                    "is_scanned": row["is_scanned"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "is_new": is_new,
                }
            raise Exception("Failed to retrieve upserted channel")
    except Exception as e:
        logger.error(f"Error upserting channel: {e}")
        raise


async def delete_channel(channel_id: str, user_id: str) -> bool:
    """
    Delete a channel by ID for a specific user.
    
    Args:
        channel_id: Channel ID
        user_id: User ID
        
    Returns:
        True if deleted, False if not found
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM auto_search_channels WHERE id = $1 AND user_id = $2",
                channel_id, user_id
            )
            # Check if a row was deleted
            return result.split()[-1] == "1"
    except Exception as e:
        logger.error(f"Error deleting channel: {e}")
        raise


async def get_channel_usernames(user_id: str) -> List[str]:
    """
    Get list of channel usernames for a user (for use in scan).
    
    Args:
        user_id: User ID
        
    Returns:
        List of channel usernames
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT channel FROM auto_search_channels WHERE user_id = $1",
                user_id
            )
            return [row["channel"] for row in rows]
    except Exception as e:
        logger.error(f"Error getting channel usernames: {e}")
        raise


async def clear_channels(user_id: str) -> int:
    """
    Clear all channels for a user.

    Args:
        user_id: User ID

    Returns:
        Number of channels deleted
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM auto_search_channels WHERE user_id = $1",
                user_id
            )
            # Extract count from result like "DELETE 5"
            return int(result.split()[-1]) if result else 0
    except Exception as e:
        logger.error(f"Error clearing channels: {e}")
        raise


async def mark_as_scanned(channel_id: str, user_id: str, is_scanned: bool = True) -> bool:
    """
    Mark a channel as scanned.

    Args:
        channel_id: Channel ID
        user_id: User ID
        is_scanned: Scanned status (default True)

    Returns:
        True if updated, False if not found
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "UPDATE auto_search_channels SET is_scanned = $1, updated_at = $2 WHERE id = $3 AND user_id = $4",
                is_scanned, datetime.utcnow(), channel_id, user_id
            )
            return result.split()[-1] == "1"
    except Exception as e:
        logger.error(f"Error marking channel as scanned: {e}")
        raise


async def get_unscanned_channels(user_id: str) -> List[Dict]:
    """
    Get all unscanned channels (is_scanned=False).

    Args:
        user_id: User ID

    Returns:
        List of unscanned channel dictionaries, ordered by depth and creation date
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, is_scanned, created_at, updated_at
                FROM auto_search_channels
                WHERE user_id = $1 AND is_scanned = FALSE
                ORDER BY depth ASC, created_at ASC
                """,
                user_id
            )
            return [
                {
                    "id": row["id"],
                    "user_id": row["user_id"],
                    "channel": row["channel"],
                    "title": row["title"],
                    "description": row["description"],
                    "subscribers": row["subscribers"],
                    "last_post_views": row["last_post_views"],
                    "last_post_date": row["last_post_date"],
                    "engagement": float(row["engagement"]) if row["engagement"] is not None else None,
                    "source": row["source"],
                    "parent_id": row["parent_id"],
                    "depth": row["depth"],
                    "is_scanned": row["is_scanned"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error getting unscanned channels: {e}")
        raise


async def get_channel_by_id(channel_id: str, user_id: str) -> Optional[Dict]:
    """
    Get a channel by ID.

    Args:
        channel_id: Channel ID
        user_id: User ID

    Returns:
        Channel dictionary or None if not found
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, is_scanned, created_at, updated_at
                FROM auto_search_channels
                WHERE id = $1 AND user_id = $2
                """,
                channel_id, user_id
            )
            if row:
                return {
                    "id": row["id"],
                    "user_id": row["user_id"],
                    "channel": row["channel"],
                    "title": row["title"],
                    "description": row["description"],
                    "subscribers": row["subscribers"],
                    "last_post_views": row["last_post_views"],
                    "last_post_date": row["last_post_date"],
                    "engagement": float(row["engagement"]) if row["engagement"] is not None else None,
                    "source": row["source"],
                    "parent_id": row["parent_id"],
                    "depth": row["depth"],
                    "is_scanned": row["is_scanned"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting channel by ID: {e}")
        raise
