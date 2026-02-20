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
