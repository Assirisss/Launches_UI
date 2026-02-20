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
