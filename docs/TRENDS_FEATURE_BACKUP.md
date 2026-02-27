# Trends Feature Backup

> **Date removed**: 2026-02-26
> **Reason**: Temporarily disabled — feature to be restored later
> **Removed from version**: main branch

This file contains the full source code of the "Trends" feature (Поиск трендов) for future restoration.

---

## Integration Points

### backend/app/main.py

Add these imports:
```python
from backend.app.routers.trends import router as trends_router
from backend.app.services.trends_service import init_trends_tables
```

Add to `lifespan()` startup (after auto-search tables init):
```python
# Initialize trends tables
await init_trends_tables()
```

Add to `lifespan()` startup (after Qdrant init):
```python
# Start trends background monitor
try:
    from backend.app.services.trends_monitor import trends_monitor_background
    asyncio.create_task(trends_monitor_background())
    logger.info("Trends monitor background task started")
except Exception as e:
    logger.error(f"Failed to start trends monitor: {e}")
```

Register router:
```python
# Trends router - for monitoring Telegram channel posts (admin only)
app.include_router(trends_router, prefix=settings.api_v1_prefix)
```

### frontend/src/App.jsx

Add import:
```jsx
import TrendSearch from './components/TrendSearch'
```

Add sidebar link (inside admin block `<>`):
```jsx
<Link
  to="/trends"
  className={`nav-item ${location.pathname === '/trends' ? 'active' : ''}`}
>
  <span className="nav-icon">📊</span>
  <span className="nav-text">Поиск трендов</span>
</Link>
```

Add route (inside protected Routes):
```jsx
<Route path="/trends" element={<TrendSearch />} />
```

### frontend/src/components/landing/LandingFeatures.jsx

Add to `blockSearch` array:
```js
{
  tag: 'Тренды',
  title: 'Поиск трендов',
  text: 'Мониторинг актуальных тем в Telegram-каналах вашей ниши. Отслеживайте, о чём говорят лидеры мнений, и используйте тренды для контента и запусков.',
  video: 'Демо поиска трендов',
},
```

Update Block 3 heading to "Поиск и аналитика" and sub to "Находите экспертов и отслеживайте тренды на автопилоте".

Use `CenteredShowcase` with `main={blockSearch[0]} secondary={blockSearch[1]}`.

---

## File: backend/app/routers/trends.py

```python
"""Trends router for monitoring Telegram channel posts."""
import asyncio
import logging
import os
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.responses import FileResponse

from backend.app.core.dependencies import get_current_active_admin
from backend.app.services.auth_service import get_current_user_from_token
from backend.app.services.trends_service import (
    add_topic, list_topics, delete_topic,
    add_channel, list_channels, delete_channel,
    update_channel_check,
    save_post, list_posts, get_post, delete_post, clear_all_posts,
)
from backend.app.models.trends import (
    AddTopicRequest, TopicResponse,
    AddChannelRequest, TrendChannelResponse,
    TrendPostResponse, TrendPostsListResponse,
    MonitorStatusResponse,
)

logger = logging.getLogger(__name__)

# Try to import Telethon for channel title resolution
try:
    from backend.app.services.telegram_parser import (
        get_telegram_client,
        extract_channel_username,
        TELETHON_AVAILABLE,
    )
except ImportError:
    TELETHON_AVAILABLE = False
    get_telegram_client = None
    extract_channel_username = None

router = APIRouter(prefix="/trends", tags=["Trends"])

# Track monitor status
_monitor_status = {"running": False, "last_run": None}

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
MEDIA_BASE_DIR = PROJECT_ROOT / "media" / "trends"


def _build_post_response(post: dict, api_prefix: str = "/api/v1") -> TrendPostResponse:
    """Convert a DB post dict to TrendPostResponse with computed fields."""
    text = post.get("text") or ""
    text_preview = text[:200] + "..." if len(text) > 200 else text
    media_paths = post.get("media_paths") or []
    media_urls = [f"{api_prefix}/trends/media/{p}" for p in media_paths]
    return TrendPostResponse(
        id=post["id"],
        user_id=post["user_id"],
        channel_id=post["channel_id"],
        channel_username=post["channel_username"],
        channel_title=post.get("channel_title"),
        telegram_message_id=post["telegram_message_id"],
        text=text,
        text_preview=text_preview,
        date=post.get("date"),
        views=post.get("views", 0),
        reactions=post.get("reactions") or [],
        media_paths=media_paths,
        media_urls=media_urls,
        is_read=post.get("is_read", False),
        created_at=post["created_at"],
    )


# --- Topics ---

@router.get("/topics", response_model=list[TopicResponse])
async def get_topics(admin_user: dict = Depends(get_current_active_admin)):
    user_id = admin_user["id"]
    topics = await list_topics(user_id)
    return [TopicResponse(**t) for t in topics]


@router.post("/topics", response_model=TopicResponse)
async def create_topic(
    request: AddTopicRequest,
    admin_user: dict = Depends(get_current_active_admin)
):
    user_id = admin_user["id"]
    if not request.keyword.strip():
        raise HTTPException(status_code=400, detail="Keyword cannot be empty")
    topic = await add_topic(user_id, request.keyword)
    return TopicResponse(**topic)


@router.delete("/topics/{topic_id}")
async def remove_topic(topic_id: str, admin_user: dict = Depends(get_current_active_admin)):
    user_id = admin_user["id"]
    deleted = await delete_topic(topic_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Topic not found")
    return {"message": "Topic deleted"}


# --- Channels ---

@router.get("/channels", response_model=list[TrendChannelResponse])
async def get_channels(admin_user: dict = Depends(get_current_active_admin)):
    user_id = admin_user["id"]
    channels = await list_channels(user_id)
    return [TrendChannelResponse(**ch) for ch in channels]


@router.post("/channels", response_model=TrendChannelResponse)
async def create_channel(
    request: AddChannelRequest,
    admin_user: dict = Depends(get_current_active_admin)
):
    user_id = admin_user["id"]

    # Parse channel username
    channel_input = request.channel.strip()
    if extract_channel_username:
        try:
            channel_username = extract_channel_username(channel_input)
            if not channel_username:
                raise ValueError("Invalid channel format")
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid channel format. Use @username or t.me/username")
    else:
        # Fallback: strip @ and t.me/ prefix
        channel_username = channel_input.lstrip("@")
        if "t.me/" in channel_username:
            channel_username = channel_username.split("t.me/")[-1].strip("/")

    # Try to resolve title via Telethon
    title = None
    if TELETHON_AVAILABLE and get_telegram_client:
        try:
            client = get_telegram_client(user_id)
            if not client.is_connected():
                await client.connect()
            if await client.is_user_authorized():
                entity = await client.get_entity(channel_username)
                title = getattr(entity, "title", None)
        except Exception as e:
            logger.warning(f"Could not resolve channel title for {channel_username}: {e}")

    ch = await add_channel(user_id, channel_username, title)
    return TrendChannelResponse(**ch)


@router.delete("/channels/{channel_id}")
async def remove_channel(channel_id: str, admin_user: dict = Depends(get_current_active_admin)):
    user_id = admin_user["id"]
    deleted = await delete_channel(channel_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Channel not found")
    return {"message": "Channel deleted"}


# --- Posts ---

@router.get("/posts", response_model=TrendPostsListResponse)
async def get_posts(
    topic: Optional[str] = None,
    channel_id: Optional[str] = None,
    offset: int = 0,
    limit: int = 30,
    admin_user: dict = Depends(get_current_active_admin)
):
    user_id = admin_user["id"]
    limit = min(limit, 100)
    result = await list_posts(user_id, topic_filter=topic, channel_filter=channel_id, offset=offset, limit=limit)
    posts = [_build_post_response(p) for p in result["posts"]]
    return TrendPostsListResponse(posts=posts, total=result["total"])


@router.get("/posts/{post_id}", response_model=TrendPostResponse)
async def get_single_post(post_id: str, admin_user: dict = Depends(get_current_active_admin)):
    user_id = admin_user["id"]
    post = await get_post(post_id, user_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return _build_post_response(post)


@router.delete("/posts")
async def remove_all_posts(admin_user: dict = Depends(get_current_active_admin)):
    """Delete all posts for the current user and reset channel last_message_id."""
    user_id = admin_user["id"]
    deleted_count = await clear_all_posts(user_id)
    return {"message": f"Deleted {deleted_count} posts", "deleted_count": deleted_count}


@router.delete("/posts/{post_id}")
async def remove_post(post_id: str, admin_user: dict = Depends(get_current_active_admin)):
    user_id = admin_user["id"]
    deleted = await delete_post(post_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Post not found")
    return {"message": "Post deleted"}


# --- Media ---

@router.get("/media/{path:path}")
async def serve_media(path: str, token: Optional[str] = None):
    """Serve trend post media files with user_id path validation.

    Accepts auth via ?token= query parameter because <img src> tags
    don't send Authorization headers.
    """
    if not token:
        raise HTTPException(status_code=401, detail="Token required")

    user = await get_current_user_from_token(token)
    if not user or not user.get("is_active"):
        raise HTTPException(status_code=401, detail="Invalid token")
    if user.get("role") not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")

    user_id = user["id"]

    # Validate that the path belongs to the current user
    if not path.startswith(f"{user_id}/"):
        raise HTTPException(status_code=403, detail="Access denied")

    file_path = MEDIA_BASE_DIR / path
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(str(file_path))


# --- Refresh & Status ---

@router.post("/refresh")
async def refresh_trends(admin_user: dict = Depends(get_current_active_admin)):
    """Manually trigger a trend check for the current user."""
    user_id = admin_user["id"]

    if not TELETHON_AVAILABLE:
        raise HTTPException(status_code=503, detail="Telethon not available")

    # Import here to avoid circular imports
    from backend.app.services.trends_monitor import fetch_posts_for_user
    from backend.app.services.trends_service import cleanup_old_posts

    try:
        expired = await cleanup_old_posts(user_id)
        result = await fetch_posts_for_user(user_id)
        return {"message": "Refresh complete", "new_posts": result.get("new_posts", 0), "channels_checked": result.get("channels_checked", 0), "expired_deleted": expired}
    except Exception as e:
        logger.error(f"Error refreshing trends for user {user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Refresh failed: {str(e)}")


@router.get("/status", response_model=MonitorStatusResponse)
async def get_monitor_status(admin_user: dict = Depends(get_current_active_admin)):
    user_id = admin_user["id"]
    channels = await list_channels(user_id)
    result = await list_posts(user_id, limit=0)
    return MonitorStatusResponse(
        running=_monitor_status["running"],
        last_run=_monitor_status["last_run"],
        channels_count=len(channels),
        posts_count=result["total"],
    )


def set_monitor_status(running: bool, last_run=None):
    """Called by trends_monitor to update status."""
    _monitor_status["running"] = running
    if last_run:
        _monitor_status["last_run"] = last_run
```

---

## File: backend/app/services/trends_service.py

```python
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
```

---

## File: backend/app/services/trends_monitor.py

```python
"""Background monitor for fetching new posts from tracked Telegram channels."""
import asyncio
import os
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)

try:
    from backend.app.services.telegram_parser import get_telegram_client, TELETHON_AVAILABLE
except ImportError:
    TELETHON_AVAILABLE = False
    get_telegram_client = None

from backend.app.services.trends_service import (
    list_channels,
    update_channel_check,
    save_post,
    get_active_admin_channels,
    cleanup_old_posts,
)

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
MEDIA_BASE_DIR = PROJECT_ROOT / "media" / "trends"
MONITOR_INTERVAL = 7200  # 2 hours


async def fetch_posts_for_user(user_id: str) -> Dict:
    """Fetch new posts for a specific user from all their active channels.

    Returns dict with {new_posts, channels_checked}.
    """
    if not TELETHON_AVAILABLE:
        raise RuntimeError("Telethon not available")

    client = get_telegram_client(user_id)
    if not client.is_connected():
        await client.connect()
    if not await client.is_user_authorized():
        logger.warning(f"Telegram not authorized for user {user_id}, skipping")
        return {"new_posts": 0, "channels_checked": 0}

    channels = await list_channels(user_id)
    new_posts_total = 0
    channels_checked = 0

    for ch in channels:
        channel_id = ch["id"]
        channel_username = ch["channel"]
        channel_title = ch.get("title")
        last_message_id = ch.get("last_message_id") or 0

        try:
            entity = await client.get_entity(channel_username)
            if not channel_title:
                channel_title = getattr(entity, "title", channel_username)

            # Fetch new messages since last_message_id
            messages = await client.get_messages(
                entity,
                limit=3,
                min_id=last_message_id
            )

            if not messages:
                channels_checked += 1
                await asyncio.sleep(1)
                continue

            max_msg_id = last_message_id

            for msg in messages:
                if not msg or not msg.id:
                    continue

                if msg.id > max_msg_id:
                    max_msg_id = msg.id

                text = msg.text or msg.message or ""
                if not text and not msg.photo:
                    continue  # skip empty posts without text or photo

                msg_date = msg.date.replace(tzinfo=None) if msg.date else None
                views = msg.views or 0

                # Extract reactions
                reactions = []
                if hasattr(msg, "reactions") and msg.reactions:
                    if hasattr(msg.reactions, "results") and msg.reactions.results:
                        for r in msg.reactions.results:
                            emoji = ""
                            if hasattr(r, "reaction"):
                                if hasattr(r.reaction, "emoticon"):
                                    emoji = r.reaction.emoticon
                            reactions.append({"emoji": emoji, "count": r.count if hasattr(r, "count") else 0})

                # Download photo if present
                media_paths = []
                has_media = bool(msg.photo) or bool(getattr(msg, 'media', None))
                logger.info(f"Msg {msg.id} in {channel_username}: photo={bool(msg.photo)}, media={bool(getattr(msg, 'media', None))}")
                if msg.photo:
                    try:
                        user_media_dir = MEDIA_BASE_DIR / user_id
                        user_media_dir.mkdir(parents=True, exist_ok=True)
                        filename = f"{channel_id}_{msg.id}.jpg"
                        file_path = user_media_dir / filename
                        if not file_path.exists():
                            downloaded = await client.download_media(msg.photo, file=str(file_path))
                            logger.info(f"Downloaded photo to {file_path}, result: {downloaded}")
                        media_paths.append(f"{user_id}/{filename}")
                    except Exception as e:
                        logger.warning(f"Failed to download media for msg {msg.id} in {channel_username}: {e}")

                # Save post
                result = await save_post(
                    user_id=user_id,
                    channel_id=channel_id,
                    channel_username=channel_username,
                    channel_title=channel_title,
                    telegram_message_id=msg.id,
                    text=text,
                    date=msg_date,
                    views=views,
                    reactions=reactions,
                    media_paths=media_paths,
                )
                if result:
                    new_posts_total += 1

            # Update last_message_id
            if max_msg_id > last_message_id:
                await update_channel_check(channel_id, user_id, max_msg_id)

            channels_checked += 1

        except Exception as e:
            logger.error(f"Error fetching posts from {channel_username} for user {user_id}: {e}")

        # Rate limiting between channels
        await asyncio.sleep(2)

    logger.info(f"User {user_id}: checked {channels_checked} channels, {new_posts_total} new posts")
    return {"new_posts": new_posts_total, "channels_checked": channels_checked}


async def trends_monitor_background():
    """Background task that runs every 2 hours to fetch new posts for all admin users."""
    from backend.app.routers.trends import set_monitor_status

    logger.info("Trends monitor background task started")
    set_monitor_status(running=True)

    while True:
        try:
            logger.info("Trends monitor: starting check cycle")

            # Get all active channels grouped by user
            all_channels = await get_active_admin_channels()

            # Group by user_id
            users = {}
            for ch in all_channels:
                uid = ch["user_id"]
                if uid not in users:
                    users[uid] = True

            for user_id in users:
                try:
                    expired = await cleanup_old_posts(user_id)
                    if expired:
                        logger.info(f"Trends cleanup: removed {expired} expired posts for user {user_id}")
                    await fetch_posts_for_user(user_id)
                except Exception as e:
                    logger.error(f"Trends monitor error for user {user_id}: {e}")

            set_monitor_status(running=True, last_run=datetime.utcnow())
            logger.info(f"Trends monitor: cycle complete, checked {len(users)} users")

        except Exception as e:
            logger.error(f"Trends monitor cycle error: {e}")

        # Wait 2 hours
        await asyncio.sleep(MONITOR_INTERVAL)
```

---

## File: backend/app/models/trends.py

```python
"""Pydantic models for Trends feature."""
from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel


class AddTopicRequest(BaseModel):
    keyword: str


class TopicResponse(BaseModel):
    id: str
    user_id: str
    keyword: str
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


class AddChannelRequest(BaseModel):
    channel: str  # @username or t.me link


class TrendChannelResponse(BaseModel):
    id: str
    user_id: str
    channel: str
    title: Optional[str] = None
    last_checked_at: Optional[datetime] = None
    last_message_id: int = 0
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


class TrendPostResponse(BaseModel):
    id: str
    user_id: str
    channel_id: str
    channel_username: str
    channel_title: Optional[str] = None
    telegram_message_id: int
    text: Optional[str] = None
    text_preview: Optional[str] = None
    date: Optional[datetime] = None
    views: int = 0
    reactions: List[Any] = []
    media_paths: List[str] = []
    media_urls: List[str] = []
    is_read: bool = False
    created_at: datetime


class TrendPostsListResponse(BaseModel):
    posts: List[TrendPostResponse]
    total: int


class MonitorStatusResponse(BaseModel):
    running: bool
    last_run: Optional[datetime] = None
    channels_count: int = 0
    posts_count: int = 0
```

---

## File: frontend/src/components/TrendSearch.jsx

```jsx
import React, { useState, useEffect, useCallback } from 'react';
import trendsAPI from '../api/trends';
import { authAPI } from '../api/auth';
import './TrendSearch.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

function TrendSearch() {
  const [activeTab, setActiveTab] = useState('posts');

  // Posts state
  const [posts, setPosts] = useState([]);
  const [postsTotal, setPostsTotal] = useState(0);
  const [postsOffset, setPostsOffset] = useState(0);
  const [postsLoading, setPostsLoading] = useState(false);
  const [selectedTopic, setSelectedTopic] = useState('');
  const [selectedChannel, setSelectedChannel] = useState('');
  const [selectedPost, setSelectedPost] = useState(null);
  const [refreshing, setRefreshing] = useState(false);

  // Topics state
  const [topics, setTopics] = useState([]);
  const [newTopic, setNewTopic] = useState('');
  const [addingTopic, setAddingTopic] = useState(false);

  // Channels state
  const [channels, setChannels] = useState([]);
  const [newChannel, setNewChannel] = useState('');
  const [addingChannel, setAddingChannel] = useState(false);

  // General
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [status, setStatus] = useState(null);

  // Load data on mount
  useEffect(() => {
    loadTopics();
    loadChannels();
    loadPosts();
    loadStatus();
  }, []);

  // Clear success after 3s
  useEffect(() => {
    if (success) {
      const t = setTimeout(() => setSuccess(null), 3000);
      return () => clearTimeout(t);
    }
  }, [success]);

  const loadStatus = async () => {
    try {
      const data = await trendsAPI.getStatus();
      setStatus(data);
    } catch (err) {
      console.warn('Could not load trends status:', err);
    }
  };

  const loadTopics = async () => {
    try {
      const data = await trendsAPI.listTopics();
      setTopics(data);
    } catch (err) {
      console.error('Error loading topics:', err);
    }
  };

  const loadChannels = async () => {
    try {
      const data = await trendsAPI.listChannels();
      setChannels(data);
    } catch (err) {
      console.error('Error loading channels:', err);
    }
  };

  const loadPosts = useCallback(async (append = false) => {
    setPostsLoading(true);
    setError(null);
    try {
      const offset = append ? postsOffset : 0;
      const data = await trendsAPI.listPosts({
        topic: selectedTopic || null,
        channelId: selectedChannel || null,
        offset,
        limit: 30,
      });
      if (append) {
        setPosts(prev => [...prev, ...data.posts]);
      } else {
        setPosts(data.posts);
      }
      setPostsTotal(data.total);
      setPostsOffset(offset + data.posts.length);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load posts');
    } finally {
      setPostsLoading(false);
    }
  }, [selectedTopic, selectedChannel, postsOffset]);

  // Reload posts when filters change
  useEffect(() => {
    setPostsOffset(0);
    loadPosts(false);
  }, [selectedTopic, selectedChannel]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setError(null);
    try {
      const result = await trendsAPI.refresh();
      setSuccess(`Обновлено: ${result.new_posts} новых постов из ${result.channels_checked} каналов`);
      loadPosts(false);
      loadStatus();
    } catch (err) {
      setError(err.response?.data?.detail || 'Refresh failed');
    } finally {
      setRefreshing(false);
    }
  };

  const handleAddTopic = async (e) => {
    e.preventDefault();
    if (!newTopic.trim()) return;
    setAddingTopic(true);
    try {
      await trendsAPI.addTopic(newTopic.trim());
      setNewTopic('');
      loadTopics();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to add topic');
    } finally {
      setAddingTopic(false);
    }
  };

  const handleDeleteTopic = async (topicId) => {
    try {
      await trendsAPI.deleteTopic(topicId);
      setTopics(prev => prev.filter(t => t.id !== topicId));
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete topic');
    }
  };

  const handleAddChannel = async (e) => {
    e.preventDefault();
    if (!newChannel.trim()) return;
    setAddingChannel(true);
    try {
      await trendsAPI.addChannel(newChannel.trim());
      setNewChannel('');
      loadChannels();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to add channel');
    } finally {
      setAddingChannel(false);
    }
  };

  const handleDeleteChannel = async (channelId) => {
    try {
      await trendsAPI.deleteChannel(channelId);
      setChannels(prev => prev.filter(c => c.id !== channelId));
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete channel');
    }
  };

  const handleClearAllPosts = async () => {
    if (!window.confirm('Удалить все посты и сбросить каналы? Это действие нельзя отменить.')) return;
    try {
      const result = await trendsAPI.clearAllPosts();
      setPosts([]);
      setPostsTotal(0);
      setPostsOffset(0);
      setSuccess(`Удалено ${result.deleted_count} постов`);
      loadStatus();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to clear posts');
    }
  };

  const handleDeletePost = async (postId) => {
    try {
      await trendsAPI.deletePost(postId);
      setPosts(prev => prev.filter(p => p.id !== postId));
      setPostsTotal(prev => prev - 1);
      setSelectedPost(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete post');
    }
  };

  const getMediaSrc = (url) => {
    if (!url) return null;
    const token = authAPI.getToken();
    const separator = url.includes('?') ? '&' : '?';
    if (url.startsWith('http')) return `${url}${separator}token=${token}`;
    return `${API_BASE_URL}${url}${separator}token=${token}`;
  };

  const formatDate = (dateStr) => {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    return d.toLocaleDateString('ru-RU', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const formatViews = (views) => {
    if (!views) return '0';
    if (views >= 1000000) return (views / 1000000).toFixed(1) + 'M';
    if (views >= 1000) return (views / 1000).toFixed(1) + 'K';
    return views.toString();
  };

  return (
    <div className="trend-search">
      <div className="trend-search-header">
        <h1>Поиск трендов</h1>
        <div className="trend-search-header-actions">
          {status && (
            <div className="trend-status-bar">
              <div className={`trend-status-dot ${status.running ? '' : 'inactive'}`}></div>
              <span>{status.channels_count} каналов, {status.posts_count} постов</span>
            </div>
          )}
        </div>
      </div>

      {error && <div className="trend-error">{error}</div>}
      {success && <div className="trend-success">{success}</div>}

      <div className="trend-tabs">
        <button
          className={`trend-tab ${activeTab === 'posts' ? 'active' : ''}`}
          onClick={() => setActiveTab('posts')}
        >
          Посты
        </button>
        <button
          className={`trend-tab ${activeTab === 'topics' ? 'active' : ''}`}
          onClick={() => setActiveTab('topics')}
        >
          Темы ({topics.length})
        </button>
        <button
          className={`trend-tab ${activeTab === 'channels' ? 'active' : ''}`}
          onClick={() => setActiveTab('channels')}
        >
          Каналы ({channels.length})
        </button>
      </div>

      {/* Posts Tab */}
      {activeTab === 'posts' && (
        <>
          <div className="trend-filters">
            <select
              className="trend-filter-select"
              value={selectedTopic}
              onChange={(e) => setSelectedTopic(e.target.value)}
            >
              <option value="">Все темы</option>
              {topics.map(t => (
                <option key={t.id} value={t.keyword}>{t.keyword}</option>
              ))}
            </select>
            <select
              className="trend-filter-select"
              value={selectedChannel}
              onChange={(e) => setSelectedChannel(e.target.value)}
            >
              <option value="">Все каналы</option>
              {channels.map(ch => (
                <option key={ch.id} value={ch.id}>
                  {ch.title || `@${ch.channel}`}
                </option>
              ))}
            </select>
            <button
              className="trend-refresh-btn"
              onClick={handleRefresh}
              disabled={refreshing}
            >
              {refreshing ? 'Обновление...' : 'Обновить'}
            </button>
            {postsTotal > 0 && (
              <button
                className="trend-clear-btn"
                onClick={handleClearAllPosts}
              >
                Очистить всё
              </button>
            )}
          </div>

          {postsLoading && posts.length === 0 ? (
            <div className="trend-loading">Загрузка постов...</div>
          ) : posts.length === 0 ? (
            <div className="trend-empty">
              Постов пока нет. Добавьте каналы и нажмите "Обновить".
            </div>
          ) : (
            <>
              <div className="trend-posts-grid">
                {posts.map(post => (
                  <div
                    key={post.id}
                    className="trend-post-card"
                    onClick={() => setSelectedPost(post)}
                  >
                    {post.media_urls && post.media_urls.length > 0 && (
                      <img
                        className="trend-post-card-image"
                        src={getMediaSrc(post.media_urls[0])}
                        alt=""
                        loading="lazy"
                        onError={(e) => { e.target.style.display = 'none'; }}
                      />
                    )}
                    <div className="trend-post-card-body">
                      <div className="trend-post-channel">
                        <div className="trend-post-channel-icon">
                          {(post.channel_title || post.channel_username || '?')[0].toUpperCase()}
                        </div>
                        <span className="trend-post-channel-name">
                          @{post.channel_username}
                          {post.channel_title && ` — ${post.channel_title}`}
                        </span>
                      </div>
                      <div className="trend-post-text">
                        {post.text_preview || post.text || ''}
                      </div>
                      <div className="trend-post-footer">
                        <span>{formatDate(post.date)}</span>
                        <span>{formatViews(post.views)} views</span>
                        {post.reactions && post.reactions.length > 0 && (
                          <div className="trend-post-reactions">
                            {post.reactions.slice(0, 5).map((r, i) => (
                              <span key={i} className="trend-post-reaction">
                                {r.emoji} {r.count}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {posts.length < postsTotal && (
                <div className="trend-load-more">
                  <button
                    className="trend-load-more-btn"
                    onClick={() => loadPosts(true)}
                    disabled={postsLoading}
                  >
                    {postsLoading ? 'Загрузка...' : 'Загрузить ещё'}
                  </button>
                </div>
              )}
            </>
          )}
        </>
      )}

      {/* Topics Tab */}
      {activeTab === 'topics' && (
        <div className="trend-topics-section">
          <form className="trend-add-form" onSubmit={handleAddTopic}>
            <input
              className="trend-add-input"
              type="text"
              placeholder="Введите ключевое слово..."
              value={newTopic}
              onChange={(e) => setNewTopic(e.target.value)}
            />
            <button className="trend-add-btn" type="submit" disabled={addingTopic || !newTopic.trim()}>
              {addingTopic ? '...' : 'Добавить'}
            </button>
          </form>
          {topics.length === 0 ? (
            <div className="trend-empty">Темы не добавлены</div>
          ) : (
            <div className="trend-chips">
              {topics.map(t => (
                <div key={t.id} className="trend-chip">
                  {t.keyword}
                  <button className="trend-chip-delete" onClick={() => handleDeleteTopic(t.id)}>
                    &times;
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Channels Tab */}
      {activeTab === 'channels' && (
        <div className="trend-channels-section">
          <form className="trend-add-form" onSubmit={handleAddChannel}>
            <input
              className="trend-add-input"
              type="text"
              placeholder="@username или https://t.me/channel"
              value={newChannel}
              onChange={(e) => setNewChannel(e.target.value)}
            />
            <button className="trend-add-btn" type="submit" disabled={addingChannel || !newChannel.trim()}>
              {addingChannel ? '...' : 'Добавить'}
            </button>
          </form>
          {channels.length === 0 ? (
            <div className="trend-empty">Каналы не добавлены</div>
          ) : (
            <table className="trend-channels-table">
              <thead>
                <tr>
                  <th>Канал</th>
                  <th>Название</th>
                  <th>Последняя проверка</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {channels.map(ch => (
                  <tr key={ch.id}>
                    <td>@{ch.channel}</td>
                    <td>{ch.title || '—'}</td>
                    <td>{ch.last_checked_at ? formatDate(ch.last_checked_at) : 'Не проверялся'}</td>
                    <td>
                      <button
                        className="trend-channel-delete-btn"
                        onClick={() => handleDeleteChannel(ch.id)}
                      >
                        Удалить
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Post Detail Modal */}
      {selectedPost && (
        <div className="trend-modal-overlay" onClick={() => setSelectedPost(null)}>
          <div className="trend-modal" onClick={(e) => e.stopPropagation()}>
            <div className="trend-modal-header">
              <h3>@{selectedPost.channel_username}{selectedPost.channel_title && ` — ${selectedPost.channel_title}`}</h3>
              <button className="trend-modal-close" onClick={() => setSelectedPost(null)}>&times;</button>
            </div>
            <div className="trend-modal-body">
              {selectedPost.media_urls && selectedPost.media_urls.map((url, i) => (
                <img
                  key={i}
                  className="trend-modal-image"
                  src={getMediaSrc(url)}
                  alt=""
                  onError={(e) => { e.target.style.display = 'none'; }}
                />
              ))}
              <div className="trend-modal-text">{selectedPost.text || ''}</div>
              <div className="trend-modal-meta">
                <span>{formatDate(selectedPost.date)}</span>
                <span>{formatViews(selectedPost.views)} views</span>
                {selectedPost.reactions && selectedPost.reactions.length > 0 && (
                  <div className="trend-post-reactions">
                    {selectedPost.reactions.map((r, i) => (
                      <span key={i} className="trend-post-reaction">{r.emoji} {r.count}</span>
                    ))}
                  </div>
                )}
                <a
                  className="trend-modal-link"
                  href={`https://t.me/${selectedPost.channel_username}/${selectedPost.telegram_message_id}`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Открыть в Telegram
                </a>
                <button
                  className="trend-channel-delete-btn"
                  onClick={() => handleDeletePost(selectedPost.id)}
                  style={{ marginLeft: 'auto' }}
                >
                  Удалить пост
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default TrendSearch;
```

---

## File: frontend/src/components/TrendSearch.css

```css
.trend-search {
  padding: 24px;
  max-width: 1400px;
  margin: 0 auto;
}

.trend-search-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}

.trend-search-header h1 {
  font-size: 24px;
  font-weight: 600;
  color: #fff;
  margin: 0;
}

.trend-search-header-actions {
  display: flex;
  gap: 12px;
  align-items: center;
}

/* Tabs */
.trend-tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 24px;
  border-bottom: 1px solid #333;
  padding-bottom: 0;
}

.trend-tab {
  padding: 10px 20px;
  background: none;
  border: none;
  color: #888;
  font-size: 14px;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: all 0.2s;
}

.trend-tab:hover {
  color: #ccc;
}

.trend-tab.active {
  color: #007aff;
  border-bottom-color: #007aff;
}

/* Filters bar */
.trend-filters {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  align-items: center;
  flex-wrap: wrap;
}

.trend-filter-select {
  padding: 8px 12px;
  background: #1e1e1e;
  border: 1px solid #333;
  border-radius: 8px;
  color: #fff;
  font-size: 13px;
  min-width: 160px;
}

.trend-filter-select:focus {
  outline: none;
  border-color: #007aff;
}

.trend-refresh-btn {
  padding: 8px 16px;
  background: #007aff;
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.2s;
}

.trend-refresh-btn:hover {
  background: #0062cc;
}

.trend-refresh-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.trend-clear-btn {
  padding: 8px 16px;
  background: transparent;
  color: #ff6666;
  border: 1px solid rgba(255, 68, 68, 0.3);
  border-radius: 8px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}

.trend-clear-btn:hover {
  background: rgba(255, 68, 68, 0.1);
  border-color: #ff4444;
}

/* Posts grid */
.trend-posts-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 16px;
}

/* Post card */
.trend-post-card {
  background: #1e1e1e;
  border: 1px solid #333;
  border-radius: 12px;
  overflow: hidden;
  cursor: pointer;
  transition: transform 0.2s, border-color 0.2s, box-shadow 0.2s;
}

.trend-post-card:hover {
  transform: translateY(-2px);
  border-color: #007aff;
  box-shadow: 0 4px 20px rgba(0, 122, 255, 0.15);
}

.trend-post-card-image {
  width: 100%;
  height: 200px;
  object-fit: cover;
  display: block;
}

.trend-post-card-body {
  padding: 14px;
}

.trend-post-channel {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.trend-post-channel-icon {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #007aff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  color: #fff;
  flex-shrink: 0;
}

.trend-post-channel-name {
  font-size: 13px;
  color: #888;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.trend-post-text {
  font-size: 14px;
  color: #ddd;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 6;
  -webkit-box-orient: vertical;
  overflow: hidden;
  margin-bottom: 12px;
  white-space: pre-wrap;
  word-break: break-word;
}

.trend-post-footer {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 12px;
  color: #666;
}

.trend-post-footer span {
  display: flex;
  align-items: center;
  gap: 4px;
}

.trend-post-reactions {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.trend-post-reaction {
  font-size: 12px;
  color: #888;
}

/* Load more */
.trend-load-more {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}

.trend-load-more-btn {
  padding: 10px 32px;
  background: #1e1e1e;
  border: 1px solid #333;
  border-radius: 8px;
  color: #fff;
  font-size: 14px;
  cursor: pointer;
  transition: border-color 0.2s;
}

.trend-load-more-btn:hover {
  border-color: #007aff;
}

.trend-load-more-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Topics tab */
.trend-topics-section {
  max-width: 600px;
}

.trend-add-form {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}

.trend-add-input {
  flex: 1;
  padding: 10px 14px;
  background: #1e1e1e;
  border: 1px solid #333;
  border-radius: 8px;
  color: #fff;
  font-size: 14px;
}

.trend-add-input:focus {
  outline: none;
  border-color: #007aff;
}

.trend-add-input::placeholder {
  color: #555;
}

.trend-add-btn {
  padding: 10px 20px;
  background: #007aff;
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
  white-space: nowrap;
}

.trend-add-btn:hover {
  background: #0062cc;
}

.trend-add-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.trend-chips {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.trend-chip {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  background: #2a2a2a;
  border: 1px solid #444;
  border-radius: 20px;
  color: #ddd;
  font-size: 13px;
}

.trend-chip-delete {
  background: none;
  border: none;
  color: #888;
  cursor: pointer;
  font-size: 16px;
  padding: 0;
  line-height: 1;
  display: flex;
  align-items: center;
}

.trend-chip-delete:hover {
  color: #ff4444;
}

/* Channels tab */
.trend-channels-section {
  max-width: 800px;
}

.trend-channels-table {
  width: 100%;
  border-collapse: collapse;
  margin-top: 4px;
}

.trend-channels-table th {
  text-align: left;
  padding: 10px 12px;
  color: #888;
  font-size: 12px;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  border-bottom: 1px solid #333;
}

.trend-channels-table td {
  padding: 12px;
  color: #ddd;
  font-size: 14px;
  border-bottom: 1px solid #222;
}

.trend-channel-delete-btn {
  background: none;
  border: 1px solid #444;
  color: #888;
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  transition: all 0.2s;
}

.trend-channel-delete-btn:hover {
  border-color: #ff4444;
  color: #ff4444;
}

/* Modal */
.trend-modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.7);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.trend-modal {
  background: #1e1e1e;
  border: 1px solid #333;
  border-radius: 16px;
  max-width: 700px;
  width: 100%;
  max-height: 85vh;
  overflow-y: auto;
}

.trend-modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid #333;
}

.trend-modal-header h3 {
  margin: 0;
  font-size: 16px;
  color: #fff;
}

.trend-modal-close {
  background: none;
  border: none;
  color: #888;
  font-size: 20px;
  cursor: pointer;
  padding: 4px;
}

.trend-modal-close:hover {
  color: #fff;
}

.trend-modal-body {
  padding: 20px;
}

.trend-modal-image {
  width: 100%;
  border-radius: 8px;
  margin-bottom: 16px;
}

.trend-modal-text {
  font-size: 15px;
  color: #ddd;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
  margin-bottom: 16px;
}

.trend-modal-meta {
  display: flex;
  gap: 16px;
  align-items: center;
  color: #888;
  font-size: 13px;
  padding-top: 12px;
  border-top: 1px solid #333;
  flex-wrap: wrap;
}

.trend-modal-link {
  color: #007aff;
  text-decoration: none;
  font-size: 13px;
}

.trend-modal-link:hover {
  text-decoration: underline;
}

/* Status & messages */
.trend-status-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #888;
}

.trend-status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #44cc44;
}

.trend-status-dot.inactive {
  background: #666;
}

.trend-empty {
  text-align: center;
  padding: 60px 20px;
  color: #666;
  font-size: 15px;
}

.trend-error {
  padding: 12px 16px;
  background: rgba(255, 68, 68, 0.1);
  border: 1px solid rgba(255, 68, 68, 0.3);
  border-radius: 8px;
  color: #ff6666;
  font-size: 14px;
  margin-bottom: 16px;
}

.trend-loading {
  text-align: center;
  padding: 40px;
  color: #888;
  font-size: 14px;
}

.trend-success {
  padding: 12px 16px;
  background: rgba(68, 204, 68, 0.1);
  border: 1px solid rgba(68, 204, 68, 0.3);
  border-radius: 8px;
  color: #66cc66;
  font-size: 14px;
  margin-bottom: 16px;
}
```

---

## File: frontend/src/api/trends.js

```js
import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1/trends';
const API_BASE_URL = import.meta.env.VITE_API_URL || '';

/**
 * Trends API for monitoring Telegram channel posts
 */
const trendsAPI = {
  // --- Topics ---

  async listTopics() {
    const response = await axiosInstance.get(`${API_PREFIX}/topics`);
    return response.data;
  },

  async addTopic(keyword) {
    const response = await axiosInstance.post(`${API_PREFIX}/topics`, { keyword });
    return response.data;
  },

  async deleteTopic(topicId) {
    const response = await axiosInstance.delete(`${API_PREFIX}/topics/${topicId}`);
    return response.data;
  },

  // --- Channels ---

  async listChannels() {
    const response = await axiosInstance.get(`${API_PREFIX}/channels`);
    return response.data;
  },

  async addChannel(channel) {
    const response = await axiosInstance.post(`${API_PREFIX}/channels`, { channel });
    return response.data;
  },

  async deleteChannel(channelId) {
    const response = await axiosInstance.delete(`${API_PREFIX}/channels/${channelId}`);
    return response.data;
  },

  // --- Posts ---

  async listPosts({ topic = null, channelId = null, offset = 0, limit = 30 } = {}) {
    const params = new URLSearchParams();
    if (topic) params.append('topic', topic);
    if (channelId) params.append('channel_id', channelId);
    params.append('offset', offset);
    params.append('limit', limit);
    const response = await axiosInstance.get(`${API_PREFIX}/posts?${params.toString()}`);
    return response.data;
  },

  async getPost(postId) {
    const response = await axiosInstance.get(`${API_PREFIX}/posts/${postId}`);
    return response.data;
  },

  async deletePost(postId) {
    const response = await axiosInstance.delete(`${API_PREFIX}/posts/${postId}`);
    return response.data;
  },

  async clearAllPosts() {
    const response = await axiosInstance.delete(`${API_PREFIX}/posts`);
    return response.data;
  },

  // --- Refresh & Status ---

  async refresh() {
    const response = await axiosInstance.post(`${API_PREFIX}/refresh`);
    return response.data;
  },

  async getStatus() {
    const response = await axiosInstance.get(`${API_PREFIX}/status`);
    return response.data;
  },

  /**
   * Get full media URL for a trend post image
   * @param {string} path - Relative media path from post.media_urls
   * @returns {string} Full URL
   */
  getMediaUrl(path) {
    // media_urls already contain the full API path like /api/v1/trends/media/...
    if (path.startsWith('/api/')) {
      return `${API_BASE_URL}${path}`;
    }
    return `${API_BASE_URL}${API_PREFIX}/media/${path}`;
  }
};

export default trendsAPI;
```

---

## Database Tables (for reference)

The feature uses 3 tables that remain in the database (not dropped):
- `trend_topics` — keyword topics for filtering
- `trend_channels` — monitored Telegram channels
- `trend_posts` — collected posts with media

Tables can be dropped manually if needed:
```sql
DROP TABLE IF EXISTS trend_posts;
DROP TABLE IF EXISTS trend_channels;
DROP TABLE IF EXISTS trend_topics;
```
