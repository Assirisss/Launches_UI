"""Trends service for tracking Telegram channel posts."""
import uuid
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict
import logging

logger = logging.getLogger(__name__)

from backend.app.services.expert_service import get_pool

TREND_POST_TTL_HOURS: int = 48  # Posts older than this are auto-deleted

_PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
_TRENDS_MEDIA_BASE = _PROJECT_ROOT / "media" / "trends"


def _delete_media_files(media_paths_list: list) -> None:
    """Remove media files for a list of relative path strings ('{user_id}/{filename}')."""
    for relative_path in media_paths_list:
        if not relative_path:
            continue
        full_path = _TRENDS_MEDIA_BASE / relative_path
        try:
            if full_path.exists():
                full_path.unlink()
                logger.info(f"Deleted expired trend media: {full_path}")
        except Exception as e:
            logger.warning(f"Failed to delete trend media file {full_path}: {e}")


async def init_trends_tables():
    """Initialize trend_topics, trend_channels, and trend_posts tables."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # trend_topics
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS trend_topics (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    keyword VARCHAR(500) NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    CONSTRAINT unique_user_keyword UNIQUE (user_id, keyword)
                )
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_trend_topics_user_id
                ON trend_topics(user_id)
            """)

            # trend_channels
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS trend_channels (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    channel VARCHAR(255) NOT NULL,
                    title VARCHAR(500),
                    last_checked_at TIMESTAMP,
                    last_message_id INTEGER DEFAULT 0,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    CONSTRAINT unique_trend_user_channel UNIQUE (user_id, channel)
                )
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_trend_channels_user_id
                ON trend_channels(user_id)
            """)

            # trend_posts
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS trend_posts (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    channel_id VARCHAR(255) NOT NULL,
                    channel_username VARCHAR(255) NOT NULL,
                    channel_title VARCHAR(500),
                    telegram_message_id INTEGER NOT NULL,
                    text TEXT,
                    date TIMESTAMP,
                    views INTEGER DEFAULT 0,
                    reactions JSONB DEFAULT '[]',
                    media_paths JSONB DEFAULT '[]',
                    is_read BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    CONSTRAINT unique_trend_post UNIQUE (user_id, channel_id, telegram_message_id)
                )
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_trend_posts_user_date
                ON trend_posts(user_id, date DESC)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_trend_posts_channel
                ON trend_posts(channel_id)
            """)

            logger.info("Trends tables initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing trends tables: {e}")
        raise


# --- Topics CRUD ---

async def add_topic(user_id: str, keyword: str) -> Dict:
    """Add a trend topic for a user."""
    topic_id = str(uuid.uuid4())
    now = datetime.utcnow()
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO trend_topics (id, user_id, keyword, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, TRUE, $4, $5)
                ON CONFLICT (user_id, keyword) DO UPDATE SET is_active = TRUE, updated_at = $5
                """,
                topic_id, user_id, keyword.strip().lower(), now, now
            )
            row = await conn.fetchrow(
                "SELECT * FROM trend_topics WHERE user_id = $1 AND keyword = $2",
                user_id, keyword.strip().lower()
            )
            return dict(row) if row else {"id": topic_id, "keyword": keyword}
    except Exception as e:
        logger.error(f"Error adding topic: {e}")
        raise


async def list_topics(user_id: str) -> List[Dict]:
    """List all active topics for a user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM trend_topics WHERE user_id = $1 AND is_active = TRUE ORDER BY created_at DESC",
                user_id
            )
            return [dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Error listing topics: {e}")
        raise


async def delete_topic(topic_id: str, user_id: str) -> bool:
    """Delete a topic by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM trend_topics WHERE id = $1 AND user_id = $2",
                topic_id, user_id
            )
            return result.split()[-1] == "1"
    except Exception as e:
        logger.error(f"Error deleting topic: {e}")
        raise


# --- Channels CRUD ---

async def add_channel(user_id: str, channel: str, title: Optional[str] = None) -> Dict:
    """Add a trend channel for monitoring."""
    channel_id = str(uuid.uuid4())
    now = datetime.utcnow()
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO trend_channels (id, user_id, channel, title, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, TRUE, $5, $6)
                ON CONFLICT (user_id, channel) DO UPDATE SET
                    title = COALESCE(EXCLUDED.title, trend_channels.title),
                    is_active = TRUE,
                    updated_at = EXCLUDED.updated_at
                """,
                channel_id, user_id, channel, title, now, now
            )
            row = await conn.fetchrow(
                "SELECT * FROM trend_channels WHERE user_id = $1 AND channel = $2",
                user_id, channel
            )
            return dict(row) if row else {"id": channel_id, "channel": channel}
    except Exception as e:
        logger.error(f"Error adding channel: {e}")
        raise


async def list_channels(user_id: str) -> List[Dict]:
    """List all active channels for a user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM trend_channels WHERE user_id = $1 AND is_active = TRUE ORDER BY created_at DESC",
                user_id
            )
            return [dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Error listing channels: {e}")
        raise


async def delete_channel(channel_id: str, user_id: str) -> bool:
    """Delete a channel by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM trend_channels WHERE id = $1 AND user_id = $2",
                channel_id, user_id
            )
            return result.split()[-1] == "1"
    except Exception as e:
        logger.error(f"Error deleting channel: {e}")
        raise


async def update_channel_check(channel_id: str, user_id: str, last_message_id: int) -> bool:
    """Update last_checked_at and last_message_id for a channel."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE trend_channels SET last_checked_at = $1, last_message_id = $2, updated_at = $1
                WHERE id = $3 AND user_id = $4
                """,
                datetime.utcnow(), last_message_id, channel_id, user_id
            )
            return result.split()[-1] == "1"
    except Exception as e:
        logger.error(f"Error updating channel check: {e}")
        raise


# --- Posts CRUD ---

async def save_post(
    user_id: str,
    channel_id: str,
    channel_username: str,
    channel_title: Optional[str],
    telegram_message_id: int,
    text: Optional[str],
    date: Optional[datetime],
    views: int = 0,
    reactions: Optional[list] = None,
    media_paths: Optional[list] = None
) -> Optional[Dict]:
    """Save a trend post. Returns None if duplicate (ON CONFLICT DO NOTHING)."""
    post_id = str(uuid.uuid4())
    now = datetime.utcnow()
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """
                INSERT INTO trend_posts
                    (id, user_id, channel_id, channel_username, channel_title,
                     telegram_message_id, text, date, views, reactions, media_paths, is_read, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb, $11::jsonb, FALSE, $12)
                ON CONFLICT (user_id, channel_id, telegram_message_id) DO NOTHING
                """,
                post_id, user_id, channel_id, channel_username, channel_title,
                telegram_message_id, text, date, views,
                json.dumps(reactions or []),
                json.dumps(media_paths or []),
                now
            )
            if "INSERT 0 0" in result:
                return None  # duplicate
            return {"id": post_id, "channel_username": channel_username, "telegram_message_id": telegram_message_id}
    except Exception as e:
        logger.error(f"Error saving post: {e}")
        raise


async def list_posts(
    user_id: str,
    topic_filter: Optional[str] = None,
    channel_filter: Optional[str] = None,
    offset: int = 0,
    limit: int = 30
) -> Dict:
    """List posts with optional filters. Returns {posts, total}."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            conditions = ["user_id = $1"]
            params: list = [user_id]
            idx = 2

            if channel_filter:
                conditions.append(f"channel_id = ${idx}")
                params.append(channel_filter)
                idx += 1

            if topic_filter:
                # Split by comma for multiple keywords
                keywords = [k.strip() for k in topic_filter.split(",") if k.strip()]
                if keywords:
                    or_clauses = []
                    for kw in keywords:
                        or_clauses.append(f"text ILIKE ${idx}")
                        params.append(f"%{kw}%")
                        idx += 1
                    conditions.append(f"({' OR '.join(or_clauses)})")

            where = " AND ".join(conditions)

            # Get total count
            count_row = await conn.fetchrow(
                f"SELECT COUNT(*) as total FROM trend_posts WHERE {where}",
                *params
            )
            total = count_row["total"] if count_row else 0

            # Get posts
            params.append(limit)
            params.append(offset)
            rows = await conn.fetch(
                f"""
                SELECT * FROM trend_posts
                WHERE {where}
                ORDER BY date DESC NULLS LAST
                LIMIT ${idx} OFFSET ${idx + 1}
                """,
                *params
            )

            posts = []
            for row in rows:
                post = dict(row)
                # Parse JSONB fields
                if isinstance(post.get("reactions"), str):
                    post["reactions"] = json.loads(post["reactions"])
                if isinstance(post.get("media_paths"), str):
                    post["media_paths"] = json.loads(post["media_paths"])
                posts.append(post)

            return {"posts": posts, "total": total}
    except Exception as e:
        logger.error(f"Error listing posts: {e}")
        raise


async def get_post(post_id: str, user_id: str) -> Optional[Dict]:
    """Get a single post by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM trend_posts WHERE id = $1 AND user_id = $2",
                post_id, user_id
            )
            if not row:
                return None
            post = dict(row)
            if isinstance(post.get("reactions"), str):
                post["reactions"] = json.loads(post["reactions"])
            if isinstance(post.get("media_paths"), str):
                post["media_paths"] = json.loads(post["media_paths"])
            return post
    except Exception as e:
        logger.error(f"Error getting post: {e}")
        raise


async def delete_post(post_id: str, user_id: str) -> bool:
    """Delete a post by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM trend_posts WHERE id = $1 AND user_id = $2",
                post_id, user_id
            )
            return result.split()[-1] == "1"
    except Exception as e:
        logger.error(f"Error deleting post: {e}")
        raise


async def clear_all_posts(user_id: str) -> int:
    """Delete all posts for a user and reset last_message_id on all their channels."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():
                result = await conn.execute(
                    "DELETE FROM trend_posts WHERE user_id = $1",
                    user_id
                )
                deleted_count = int(result.split()[-1])
                await conn.execute(
                    "UPDATE trend_channels SET last_message_id = 0 WHERE user_id = $1",
                    user_id
                )
            logger.info(f"Cleared {deleted_count} posts and reset channels for user {user_id}")
            return deleted_count
    except Exception as e:
        logger.error(f"Error clearing all posts: {e}")
        raise


async def cleanup_old_posts(user_id: str, max_age_hours: int = TREND_POST_TTL_HOURS) -> int:
    """Delete posts older than max_age_hours and remove their media files from disk."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, media_paths FROM trend_posts
                WHERE user_id = $1 AND created_at < NOW() - ($2 * INTERVAL '1 hour')
                """,
                user_id, max_age_hours,
            )
            if not rows:
                return 0

            expired_ids = [row["id"] for row in rows]

            all_media_paths = []
            for row in rows:
                mp = row["media_paths"]
                if isinstance(mp, str):
                    mp = json.loads(mp)
                if isinstance(mp, list):
                    all_media_paths.extend(mp)

            result = await conn.execute(
                "DELETE FROM trend_posts WHERE id = ANY($1::text[]) AND user_id = $2",
                expired_ids, user_id,
            )
            deleted_count = int(result.split()[-1])
            logger.info(f"Cleanup: deleted {deleted_count} expired posts (>{max_age_hours}h) for user {user_id}")

            if all_media_paths:
                _delete_media_files(all_media_paths)

            return deleted_count
    except Exception as e:
        logger.error(f"Error cleaning up old posts for user {user_id}: {e}")
        raise


async def get_active_admin_channels() -> List[Dict]:
    """Get all active channels across all admin/super_admin users (for background monitor)."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT tc.*, u.role FROM trend_channels tc
                JOIN users u ON u.id = tc.user_id
                WHERE tc.is_active = TRUE AND u.role IN ('admin', 'super_admin')
                ORDER BY tc.user_id, tc.created_at
                """
            )
            return [dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Error getting active admin channels: {e}")
        raise
