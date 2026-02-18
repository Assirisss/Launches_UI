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


async def init_auto_search_folders_table():
    """Initialize the auto_search_folders table and migrate folder_id column."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create folders table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS auto_search_folders (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    name VARCHAR(255) NOT NULL,
                    color VARCHAR(50),
                    position INTEGER DEFAULT 0,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_search_folders_user_id
                ON auto_search_folders(user_id)
            """)

            # Add folder_id column to auto_search_channels
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='auto_search_channels' AND column_name='folder_id') THEN
                        ALTER TABLE auto_search_channels ADD COLUMN folder_id VARCHAR(255);
                    END IF;
                END $$;
            """)

            # Add FK from channels to folders
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.table_constraints
                        WHERE constraint_name = 'fk_channel_folder'
                    ) THEN
                        ALTER TABLE auto_search_channels
                        ADD CONSTRAINT fk_channel_folder
                        FOREIGN KEY (folder_id) REFERENCES auto_search_folders(id)
                        ON DELETE CASCADE;
                    END IF;
                END $$;
            """)

            # Migrate unique constraint: (user_id, channel) → (user_id, channel, folder_id)
            # Drop old constraint and create new one using a unique index with COALESCE
            await conn.execute("""
                DO $$
                BEGIN
                    -- Drop old unique constraint if it exists
                    IF EXISTS (
                        SELECT 1 FROM information_schema.table_constraints
                        WHERE constraint_name = 'unique_user_channel'
                        AND table_name = 'auto_search_channels'
                    ) THEN
                        ALTER TABLE auto_search_channels DROP CONSTRAINT unique_user_channel;
                    END IF;
                END $$;
            """)

            # Create unique index that allows same channel in different folders
            await conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS unique_user_channel_folder
                ON auto_search_channels (user_id, channel, COALESCE(folder_id, '__none__'))
            """)

            # Index for folder_id lookups
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_auto_search_channels_folder
                ON auto_search_channels(folder_id)
            """)

            logger.info("Auto-search folders table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing auto-search folders table: {e}")
        raise


# --- Folder CRUD ---

async def create_folder(user_id: str, name: str, color: Optional[str] = None) -> Dict:
    """Create a new auto-search folder."""
    folder_id = str(uuid.uuid4())
    now = datetime.utcnow()
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Get next position
            max_pos = await conn.fetchval(
                "SELECT COALESCE(MAX(position), -1) FROM auto_search_folders WHERE user_id = $1",
                user_id
            )
            position = max_pos + 1

            await conn.execute(
                """
                INSERT INTO auto_search_folders (id, user_id, name, color, position, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                folder_id, user_id, name, color, position, now, now
            )
            return {
                "id": folder_id,
                "name": name,
                "color": color,
                "position": position,
                "channel_count": 0,
                "created_at": now,
                "updated_at": now,
            }
    except Exception as e:
        logger.error(f"Error creating folder: {e}")
        raise


async def list_folders(user_id: str) -> List[Dict]:
    """List all folders for a user with channel counts."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT f.id, f.name, f.color, f.position, f.created_at, f.updated_at,
                       COUNT(c.id) AS channel_count
                FROM auto_search_folders f
                LEFT JOIN auto_search_channels c ON c.folder_id = f.id
                WHERE f.user_id = $1
                GROUP BY f.id
                ORDER BY f.position ASC, f.created_at ASC
                """,
                user_id
            )
            return [
                {
                    "id": row["id"],
                    "name": row["name"],
                    "color": row["color"],
                    "position": row["position"],
                    "channel_count": row["channel_count"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing folders: {e}")
        raise


async def get_folder(folder_id: str, user_id: str) -> Optional[Dict]:
    """Get a single folder by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT f.id, f.name, f.color, f.position, f.created_at, f.updated_at,
                       COUNT(c.id) AS channel_count
                FROM auto_search_folders f
                LEFT JOIN auto_search_channels c ON c.folder_id = f.id
                WHERE f.id = $1 AND f.user_id = $2
                GROUP BY f.id
                """,
                folder_id, user_id
            )
            if row:
                return {
                    "id": row["id"],
                    "name": row["name"],
                    "color": row["color"],
                    "position": row["position"],
                    "channel_count": row["channel_count"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting folder: {e}")
        raise


async def update_folder(folder_id: str, user_id: str, name: Optional[str] = None, color: Optional[str] = None, position: Optional[int] = None) -> Optional[Dict]:
    """Update a folder's properties."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Build dynamic SET clause
            sets = ["updated_at = $3"]
            params = [folder_id, user_id, datetime.utcnow()]
            idx = 4

            if name is not None:
                sets.append(f"name = ${idx}")
                params.append(name)
                idx += 1
            if color is not None:
                sets.append(f"color = ${idx}")
                params.append(color)
                idx += 1
            if position is not None:
                sets.append(f"position = ${idx}")
                params.append(position)
                idx += 1

            result = await conn.execute(
                f"UPDATE auto_search_folders SET {', '.join(sets)} WHERE id = $1 AND user_id = $2",
                *params
            )
            if result.split()[-1] == "0":
                return None

            return await get_folder(folder_id, user_id)
    except Exception as e:
        logger.error(f"Error updating folder: {e}")
        raise


async def delete_folder(folder_id: str, user_id: str) -> bool:
    """Delete a folder (CASCADE deletes channels inside)."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM auto_search_folders WHERE id = $1 AND user_id = $2",
                folder_id, user_id
            )
            return result.split()[-1] == "1"
    except Exception as e:
        logger.error(f"Error deleting folder: {e}")
        raise


def _channel_from_row(row) -> Dict:
    """Convert a database row to a channel dictionary."""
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
        "folder_id": row["folder_id"] if "folder_id" in row.keys() else None,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


_CHANNEL_COLUMNS = "id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, is_scanned, folder_id, created_at, updated_at"


async def list_channels(user_id: str, folder_id: Optional[str] = "__unset__") -> List[Dict]:
    """
    List channels for a specific user, optionally filtered by folder.

    Args:
        user_id: User ID
        folder_id: If "__unset__" (default), return ALL channels.
                   If None, return channels with no folder.
                   If a string, return channels in that folder.

    Returns:
        List of channel dictionaries
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if folder_id == "__unset__":
                rows = await conn.fetch(
                    f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE user_id = $1 ORDER BY created_at DESC",
                    user_id
                )
            elif folder_id is None:
                rows = await conn.fetch(
                    f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE user_id = $1 AND folder_id IS NULL ORDER BY created_at DESC",
                    user_id
                )
            else:
                rows = await conn.fetch(
                    f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE user_id = $1 AND folder_id = $2 ORDER BY created_at DESC",
                    user_id, folder_id
                )
            return [_channel_from_row(row) for row in rows]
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
    depth: int = 0,
    folder_id: Optional[str] = None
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
        folder_id: Folder ID (None = unfiled)

    Returns:
        Channel dictionary with 'is_new' field indicating if it was inserted (True) or updated (False)
    """
    channel_id = str(uuid.uuid4())
    now = datetime.utcnow()

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Check if channel already exists in same folder
            if folder_id is not None:
                existing = await conn.fetchrow(
                    "SELECT id FROM auto_search_channels WHERE user_id = $1 AND channel = $2 AND folder_id = $3",
                    user_id, channel, folder_id
                )
            else:
                existing = await conn.fetchrow(
                    "SELECT id FROM auto_search_channels WHERE user_id = $1 AND channel = $2 AND folder_id IS NULL",
                    user_id, channel
                )
            is_new = existing is None

            # Use INSERT ... ON CONFLICT (unique index) to upsert
            await conn.execute(
                """
                INSERT INTO auto_search_channels (id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, is_scanned, folder_id, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
                ON CONFLICT (user_id, channel, COALESCE(folder_id, '__none__'))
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
                channel_id, user_id, channel, title, description, subscribers, last_post_views, last_post_date, engagement, source, parent_id, depth, False, folder_id, now, now
            )

            # Fetch the created/updated channel
            if folder_id is not None:
                row = await conn.fetchrow(
                    f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE user_id = $1 AND channel = $2 AND folder_id = $3",
                    user_id, channel, folder_id
                )
            else:
                row = await conn.fetchrow(
                    f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE user_id = $1 AND channel = $2 AND folder_id IS NULL",
                    user_id, channel
                )

            if row:
                result = _channel_from_row(row)
                result["is_new"] = is_new
                return result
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


async def get_channel_usernames(user_id: str, folder_id: Optional[str] = "__unset__") -> List[str]:
    """
    Get list of channel usernames for a user (for use in scan).

    Args:
        user_id: User ID
        folder_id: Filter by folder (see list_channels for semantics)

    Returns:
        List of channel usernames
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if folder_id == "__unset__":
                rows = await conn.fetch(
                    "SELECT channel FROM auto_search_channels WHERE user_id = $1",
                    user_id
                )
            elif folder_id is None:
                rows = await conn.fetch(
                    "SELECT channel FROM auto_search_channels WHERE user_id = $1 AND folder_id IS NULL",
                    user_id
                )
            else:
                rows = await conn.fetch(
                    "SELECT channel FROM auto_search_channels WHERE user_id = $1 AND folder_id = $2",
                    user_id, folder_id
                )
            return [row["channel"] for row in rows]
    except Exception as e:
        logger.error(f"Error getting channel usernames: {e}")
        raise


async def clear_channels(user_id: str, folder_id: Optional[str] = "__unset__") -> int:
    """
    Clear channels for a user, optionally scoped to a folder.

    Args:
        user_id: User ID
        folder_id: If "__unset__", clear ALL. If None, clear unfiled. If string, clear that folder.

    Returns:
        Number of channels deleted
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if folder_id == "__unset__":
                result = await conn.execute(
                    "DELETE FROM auto_search_channels WHERE user_id = $1",
                    user_id
                )
            elif folder_id is None:
                result = await conn.execute(
                    "DELETE FROM auto_search_channels WHERE user_id = $1 AND folder_id IS NULL",
                    user_id
                )
            else:
                result = await conn.execute(
                    "DELETE FROM auto_search_channels WHERE user_id = $1 AND folder_id = $2",
                    user_id, folder_id
                )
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


async def get_unscanned_channels(user_id: str, folder_id: Optional[str] = "__unset__") -> List[Dict]:
    """
    Get all unscanned channels (is_scanned=False), optionally filtered by folder.

    Args:
        user_id: User ID
        folder_id: Filter by folder (see list_channels for semantics)

    Returns:
        List of unscanned channel dictionaries, ordered by depth and creation date
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if folder_id == "__unset__":
                rows = await conn.fetch(
                    f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE user_id = $1 AND is_scanned = FALSE ORDER BY depth ASC, created_at ASC",
                    user_id
                )
            elif folder_id is None:
                rows = await conn.fetch(
                    f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE user_id = $1 AND is_scanned = FALSE AND folder_id IS NULL ORDER BY depth ASC, created_at ASC",
                    user_id
                )
            else:
                rows = await conn.fetch(
                    f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE user_id = $1 AND is_scanned = FALSE AND folder_id = $2 ORDER BY depth ASC, created_at ASC",
                    user_id, folder_id
                )
            return [_channel_from_row(row) for row in rows]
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
                f"SELECT {_CHANNEL_COLUMNS} FROM auto_search_channels WHERE id = $1 AND user_id = $2",
                channel_id, user_id
            )
            if row:
                return _channel_from_row(row)
            return None
    except Exception as e:
        logger.error(f"Error getting channel by ID: {e}")
        raise
