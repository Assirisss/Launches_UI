"""Auto-Search router for scanning Telegram channels and finding similar ones."""
import logging
from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel

from backend.app.core.dependencies import get_current_active_admin
from backend.app.services.auto_search_service import (
    list_channels,
    upsert_channel,
    delete_channel,
    get_channel_usernames,
)

logger = logging.getLogger(__name__)

# Try to import telethon components
try:
    from telethon import functions
    from telethon.tl.types import Channel
    from backend.app.services.telegram_parser import (
        get_telegram_client,
        extract_channel_username,
        TELETHON_AVAILABLE,
    )
    AUTOSEARCH_AVAILABLE = TELETHON_AVAILABLE
except ImportError as e:
    logger.warning(f"Auto-search dependencies not available: {e}")
    AUTOSEARCH_AVAILABLE = False
    functions = None
    Channel = None
    get_telegram_client = None
    extract_channel_username = None


router = APIRouter(prefix="/auto-search", tags=["AutoSearch"])


class AddChannelRequest(BaseModel):
    """Request model for adding a channel."""
    channel: str


class ChannelResponse(BaseModel):
    """Channel response model."""
    id: str
    user_id: str
    channel: str
    title: Optional[str] = None
    description: Optional[str] = None
    subscribers: Optional[int] = None
    last_post_views: Optional[int] = None
    last_post_date: Optional[datetime] = None
    engagement: Optional[float] = None
    source: str
    created_at: datetime
    updated_at: datetime


class ChannelsListResponse(BaseModel):
    """Response model for list of channels."""
    channels: List[ChannelResponse]
    total: int


class ScanRequest(BaseModel):
    """Request model for scanning channels."""
    limit: int = 20
    min_subscribers: Optional[int] = None


class ScanResponse(BaseModel):
    """Response model for scan results."""
    channels: List[ChannelResponse]
    total_scanned: int
    message: str
    channels_exhausted: bool = False


async def get_channel_info(client, channel_username: str) -> Optional[dict]:
    """
    Get channel information including subscribers, last post views, date and description.
    
    Args:
        client: Telethon client instance
        channel_username: Channel username (without @)
        
    Returns:
        Dict with channel info or None if failed
    """
    try:
        # Get channel entity
        entity = await client.get_entity(channel_username)
        
        if not isinstance(entity, Channel):
            logger.warning(f"{channel_username} is not a channel")
            return None
        
        # Get full channel info for subscribers count and description
        full_channel = await client(functions.channels.GetFullChannelRequest(entity))
        subscribers = full_channel.full_chat.participants_count if full_channel.full_chat else None
        description = full_channel.full_chat.about if full_channel.full_chat and hasattr(full_channel.full_chat, 'about') else None
        
        # Get last message for views and date
        last_post_views = None
        last_post_date = None
        try:
            messages = await client.get_messages(entity, limit=1)
            if messages and len(messages) > 0:
                msg = messages[0]
                if hasattr(msg, 'views') and msg.views is not None:
                    last_post_views = msg.views
                if hasattr(msg, 'date') and msg.date is not None:
                    last_post_date = msg.date.replace(tzinfo=None)
        except Exception as e:
            logger.warning(f"Could not get last post for {channel_username}: {e}")
        
        return {
            "channel": channel_username,
            "title": entity.title if hasattr(entity, 'title') else None,
            "description": description,
            "subscribers": subscribers,
            "last_post_views": last_post_views,
            "last_post_date": last_post_date,
        }
        
    except Exception as e:
        logger.warning(f"Failed to get info for channel {channel_username}: {e}")
        return None


async def calculate_engagement(client, entity) -> Optional[float]:
    """
    Calculate average engagement across multiple recent posts.

    Formula: (total reactions / views) * 100 averaged over 3-5 posts

    Args:
        client: Telethon client instance
        entity: Channel entity

    Returns:
        Average engagement percentage or None if cannot calculate
    """
    try:
        # Get up to 10 recent posts
        messages = await client.get_messages(entity, limit=10)

        if not messages:
            return None

        # Calculate engagement for each post that has views
        engagements = []

        for msg in messages[:5]:  # Take up to 5 most recent posts
            # Skip if no views
            if not msg.views or msg.views == 0:
                continue

            # Calculate total reactions for this post
            total_reactions = 0
            if hasattr(msg, 'reactions') and msg.reactions:
                if hasattr(msg.reactions, 'results') and msg.reactions.results:
                    for reaction in msg.reactions.results:
                        if hasattr(reaction, 'count'):
                            total_reactions += reaction.count

            # Calculate engagement for this post
            post_engagement = (total_reactions / msg.views) * 100
            engagements.append(post_engagement)

            logger.debug(
                f"Post engagement: {post_engagement:.2f}% "
                f"(views: {msg.views}, reactions: {total_reactions})"
            )

        # Return average if we have at least one valid post
        if engagements:
            avg_engagement = sum(engagements) / len(engagements)
            logger.info(
                f"Average engagement: {avg_engagement:.2f}% "
                f"(based on {len(engagements)} posts)"
            )
            return round(avg_engagement, 2)

        # No posts with views found
        logger.warning("No posts with views found for engagement calculation")
        return None

    except Exception as e:
        logger.warning(f"Failed to calculate engagement: {e}")
        return None


async def get_similar_channels(client, channel_username: str) -> List[str]:
    """
    Get similar/recommended channels for a given channel.
    
    Uses Telegram's GetChannelRecommendationsRequest API.
    
    Args:
        client: Telethon client instance
        channel_username: Channel username (without @)
        
    Returns:
        List of similar channel usernames
    """
    try:
        entity = await client.get_entity(channel_username)
        
        if not isinstance(entity, Channel):
            return []
        
        # Get recommendations
        result = await client(functions.channels.GetChannelRecommendationsRequest(
            channel=entity
        ))
        
        similar = []
        if hasattr(result, 'chats') and result.chats:
            for chat in result.chats:
                if hasattr(chat, 'username') and chat.username:
                    similar.append(chat.username)
        
        logger.info(f"Found {len(similar)} similar channels for {channel_username}")
        return similar
        
    except Exception as e:
        logger.warning(f"Failed to get similar channels for {channel_username}: {e}")
        return []


@router.get("/channels", response_model=ChannelsListResponse)
async def get_channels(admin_user: dict = Depends(get_current_active_admin)):
    """
    Get list of channels for current user.
    
    Admin only endpoint.
    
    Returns:
        ChannelsListResponse with list of channels
    """
    try:
        user_id = admin_user["id"]
        channels = await list_channels(user_id)
        
        return ChannelsListResponse(
            channels=[ChannelResponse(**ch) for ch in channels],
            total=len(channels)
        )
    except Exception as e:
        logger.error(f"Error listing channels: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list channels: {str(e)}"
        )


@router.post("/channels", response_model=ChannelResponse)
async def add_channel(
    request: AddChannelRequest,
    admin_user: dict = Depends(get_current_active_admin)
):
    """
    Add a channel to the user's list.
    
    Admin only endpoint.
    
    Args:
        request: AddChannelRequest with channel URL or username
        
    Returns:
        ChannelResponse with added channel info
    """
    user_id = admin_user["id"]
    
    # Parse and validate channel username
    try:
        channel_username = extract_channel_username(request.channel)
        if not channel_username:
            raise ValueError("Invalid channel format")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid channel format: {str(e)}"
        )
    
    # Add channel to database (without fetching info yet)
    try:
        channel = await upsert_channel(
            user_id=user_id,
            channel=channel_username,
            source="seed"
        )
        return ChannelResponse(**channel)
    except Exception as e:
        logger.error(f"Error adding channel: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to add channel: {str(e)}"
        )


@router.delete("/channels/{channel_id}")
async def remove_channel(
    channel_id: str,
    admin_user: dict = Depends(get_current_active_admin)
):
    """
    Delete a channel from the user's list.
    
    Admin only endpoint.
    
    Args:
        channel_id: Channel ID to delete
        
    Returns:
        Success message
    """
    user_id = admin_user["id"]
    
    try:
        deleted = await delete_channel(channel_id, user_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Channel not found"
            )
        return {"message": "Channel deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting channel: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete channel: {str(e)}"
        )


@router.post("/scan", response_model=ScanResponse)
async def scan_channels(
    request: ScanRequest,
    admin_user: dict = Depends(get_current_active_admin)
):
    """
    Scan Telegram channels and find similar ones.
    Uses channels from the database as seed channels.
    
    Admin only endpoint.
    
    Args:
        request: ScanRequest with optional limit (default 20)
        
    Returns:
        ScanResponse with list of channel info (up to limit)
    """
    if not AUTOSEARCH_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram auto-search is not available. Please install telethon."
        )
    
    user_id = admin_user["id"]
    limit = min(request.limit, 50)  # Cap at 50 to prevent abuse
    
    # Get seed channels from database
    try:
        seed_channels = await get_channel_usernames(user_id)
        if not seed_channels:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No channels found. Please add at least one channel first."
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting seed channels: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get channels: {str(e)}"
        )
    
    # Get Telegram client
    try:
        client = get_telegram_client(user_id)
        
        # Connect if not connected
        if not client.is_connected():
            await client.connect()
        
        # Check authorization
        if not await client.is_user_authorized():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Telegram session not authorized. Please authorize in Settings first."
            )
            
    except HTTPException:
        raise
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Failed to connect to Telegram: {error_msg}")
        
        if "key is not registered" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Telegram session is not authorized. Please authorize in Settings."
            )
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to connect to Telegram: {error_msg}"
        )
    
    # BFS-like expansion to find channels
    seen = set()
    queue = list(seed_channels)
    new_channels_found = 0
    total_processed = 0

    while queue and new_channels_found < limit:
        channel_username = queue.pop(0)

        # Skip if already processed
        if channel_username.lower() in seen:
            continue
        seen.add(channel_username.lower())

        # Get channel info
        info = await get_channel_info(client, channel_username)
        if info:
            # Filter by min_subscribers if specified
            if request.min_subscribers is not None:
                subscribers = info.get("subscribers")
                if subscribers is None or subscribers < request.min_subscribers:
                    logger.info(f"Skipping {channel_username}: {subscribers} subscribers < {request.min_subscribers} min")
                    continue

            # Get channel entity for engagement calculation
            try:
                entity = await client.get_entity(channel_username)
                engagement = await calculate_engagement(client, entity)
            except Exception as e:
                logger.warning(f"Failed to calculate engagement for {channel_username}: {e}")
                engagement = None

            # Upsert to database
            try:
                # Determine source: if it was in seed_channels, it's seed, otherwise discovered
                source = "seed" if channel_username in seed_channels else "discovered"
                result = await upsert_channel(
                    user_id=user_id,
                    channel=info["channel"],
                    title=info.get("title"),
                    description=info.get("description"),
                    subscribers=info.get("subscribers"),
                    last_post_views=info.get("last_post_views"),
                    last_post_date=info.get("last_post_date"),
                    engagement=engagement,
                    source=source
                )
                total_processed += 1

                # Only increment counter for NEW channels
                if result.get("is_new", False):
                    new_channels_found += 1
                    logger.info(f"Found new channel: {channel_username} ({new_channels_found}/{limit})")
                else:
                    logger.info(f"Updated existing channel: {channel_username}")
            except Exception as e:
                logger.warning(f"Failed to upsert channel {channel_username}: {e}")

            # Get similar channels if we need more
            if new_channels_found < limit:
                similar = await get_similar_channels(client, channel_username)
                for similar_ch in similar:
                    if similar_ch.lower() not in seen:
                        queue.append(similar_ch)

    # Determine if we exhausted all channels
    channels_exhausted = False
    exhaustion_message = ""

    if new_channels_found < limit and len(queue) == 0:
        channels_exhausted = True
        exhaustion_message = (
            f" Похожие каналы закончились (найдено {new_channels_found} новых из {limit}). "
            f"Добавьте новые seed-каналы для продолжения поиска."
        )
        logger.info(f"Search exhausted: {new_channels_found}/{limit} new channels found, queue empty")

    # Return updated list from database
    try:
        all_channels = await list_channels(user_id)

        # Build success message
        base_message = f"Scanned {len(seen)} channels, found {new_channels_found} new channels (updated {total_processed - new_channels_found} existing)"
        final_message = base_message + exhaustion_message

        return ScanResponse(
            channels=[ChannelResponse(**ch) for ch in all_channels],
            total_scanned=len(seen),
            message=final_message,
            channels_exhausted=channels_exhausted
        )
    except Exception as e:
        logger.error(f"Error fetching updated channels: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scan completed but failed to fetch results: {str(e)}"
        )
