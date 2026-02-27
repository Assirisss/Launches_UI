"""Auto-Search router for scanning Telegram channels and finding similar ones."""
import asyncio
import logging
from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, status, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from backend.app.core.dependencies import get_current_active_pro_or_admin
from backend.app.services.auto_search_service import (
    list_channels,
    upsert_channel,
    delete_channel,
    get_channel_usernames,
    get_unscanned_channels,
    get_channel_by_id,
    mark_as_scanned,
    create_folder,
    list_folders,
    get_folder,
    update_folder,
    delete_folder,
)
from backend.app.models.auto_search import (
    StartScanRequest,
    StartScanResponse,
    AddChannelRequest as AddChannelModel,
    FolderCreate,
    FolderUpdate,
    FolderResponse,
    ChannelResponse as NewChannelResponse,
    ChannelsListResponse as NewChannelsListResponse,
    ScanProgressUpdate,
    ScanCompleted,
    ScanError,
    ScanCancelled,
)
from backend.app.services.scan_manager import scan_manager
from backend.app.services.usage_service import check_quota, record_usage

logger = logging.getLogger(__name__)

# Try to import telethon components
try:
    from telethon import functions
    from telethon.tl.types import Channel
    from telethon.errors import FloodWaitError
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
    FloodWaitError = None
    get_telegram_client = None
    extract_channel_username = None


router = APIRouter(prefix="/auto-search", tags=["AutoSearch"])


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
    parent_id: Optional[str] = None
    depth: int = 0
    is_scanned: bool = False
    folder_id: Optional[str] = None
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
    max_subscribers: Optional[int] = None


class ScanResponse(BaseModel):
    """Response model for scan results."""
    channels: List[ChannelResponse]
    total_scanned: int
    message: str
    channels_exhausted: bool = False


# --- Folder endpoints ---

@router.post("/folders", response_model=FolderResponse)
async def create_folder_endpoint(
    request: FolderCreate,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """Create a new auto-search folder."""
    user_id = admin_user["id"]
    try:
        folder = await create_folder(user_id, request.name, request.color)
        return FolderResponse(**folder)
    except Exception as e:
        logger.error(f"Error creating folder: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create folder: {str(e)}")


@router.get("/folders", response_model=List[FolderResponse])
async def list_folders_endpoint(
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """List all folders with channel counts."""
    user_id = admin_user["id"]
    try:
        folders = await list_folders(user_id)
        return [FolderResponse(**f) for f in folders]
    except Exception as e:
        logger.error(f"Error listing folders: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list folders: {str(e)}")


@router.put("/folders/{folder_id}", response_model=FolderResponse)
async def update_folder_endpoint(
    folder_id: str,
    request: FolderUpdate,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """Update a folder."""
    user_id = admin_user["id"]
    try:
        folder = await update_folder(folder_id, user_id, request.name, request.color, request.position)
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")
        return FolderResponse(**folder)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating folder: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update folder: {str(e)}")


@router.delete("/folders/{folder_id}")
async def delete_folder_endpoint(
    folder_id: str,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """Delete a folder and all its channels."""
    user_id = admin_user["id"]
    try:
        deleted = await delete_folder(folder_id, user_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Folder not found")
        return {"message": "Folder deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting folder: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to delete folder: {str(e)}")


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
async def get_channels(
    folder_id: Optional[str] = None,
    show_all: bool = True,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Get list of channels for current user, optionally filtered by folder.

    Query params:
        folder_id: Filter by folder ID. If omitted and show_all=True, returns all channels.
        show_all: If True (default) and no folder_id, returns all channels. If False and no folder_id, returns unfiled channels.
    """
    try:
        user_id = admin_user["id"]
        if folder_id:
            channels = await list_channels(user_id, folder_id=folder_id)
        elif show_all:
            channels = await list_channels(user_id)  # default "__unset__" = all
        else:
            channels = await list_channels(user_id, folder_id=None)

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
    request: AddChannelModel,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Add a channel to the user's list, optionally into a folder.

    Args:
        request: AddChannelRequest with channel URL/username and optional folder_id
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

    # Validate folder exists if provided
    if request.folder_id:
        folder = await get_folder(request.folder_id, user_id)
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")

    # Add channel to database (without fetching info yet)
    try:
        channel = await upsert_channel(
            user_id=user_id,
            channel=channel_username,
            source="seed",
            folder_id=request.folder_id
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
    admin_user: dict = Depends(get_current_active_pro_or_admin)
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
    admin_user: dict = Depends(get_current_active_pro_or_admin)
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
    user_role = admin_user.get("role", "user")
    limit = min(request.limit, 50)  # Cap at 50 to prevent abuse

    # Check channel_search quota (skip for super_admin)
    if user_role != "super_admin":
        quota = await check_quota(user_id, "channel_search")
        if not quota["allowed"]:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Достигнут дневной лимит автопоиска каналов. Попробуйте завтра."
            )
        remaining = (quota["daily_limit"] - quota["daily_used"]) if quota["daily_limit"] else limit
        limit = min(limit, remaining)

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
        client = await get_telegram_client(user_id)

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

            # Filter by max_subscribers if specified
            if request.max_subscribers is not None and request.max_subscribers > 0:
                subscribers = info.get("subscribers")
                if subscribers is not None and subscribers > request.max_subscribers:
                    logger.info(f"Skipping {channel_username}: {subscribers} subscribers > {request.max_subscribers} max")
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
                    await record_usage(user_id, "channel_search", "auto-search/scan")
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


@router.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    """
    WebSocket endpoint for scan progress updates.

    Args:
        websocket: WebSocket connection
        task_id: Scan task ID
    """
    await websocket.accept()

    if not await scan_manager.add_websocket(task_id, websocket):
        await websocket.close(code=1008, reason="Task not found")
        return

    try:
        while True:
            data = await websocket.receive_json()
            if data.get("action") == "cancel":
                scan_manager.cancel_task(task_id)
                await scan_manager.send_cancelled(task_id, ScanCancelled(
                    task_id=task_id,
                    message="Scan cancelled by user"
                ))
                break
    except WebSocketDisconnect:
        pass
    finally:
        await scan_manager.remove_websocket(task_id, websocket)


@router.post("/scan/start", response_model=StartScanResponse)
async def start_scan(
    request: StartScanRequest,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Start scanning all unscanned channels.

    Algorithm:
    1. Get all is_scanned=False channels
    2. Create task
    3. Launch background scanning via asyncio.create_task
    4. Return task_id for WebSocket connection

    Admin only endpoint.

    Args:
        request: StartScanRequest with limit and optional min_subscribers

    Returns:
        StartScanResponse with task_id and websocket_url
    """
    if not AUTOSEARCH_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram auto-search is not available. Please install telethon."
        )

    user_id = admin_user["id"]
    user_role = admin_user.get("role", "user")
    scan_folder_id = request.folder_id

    # Check channel_search quota (skip for super_admin)
    effective_limit = request.limit
    if user_role != "super_admin":
        quota = await check_quota(user_id, "channel_search")
        if not quota["allowed"]:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Достигнут дневной лимит автопоиска каналов. Попробуйте завтра."
            )
        remaining = (quota["daily_limit"] - quota["daily_used"]) if quota["daily_limit"] else request.limit
        effective_limit = min(request.limit, remaining)

    # Validate folder exists if provided
    if scan_folder_id:
        folder = await get_folder(scan_folder_id, user_id)
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")

    # Get unscanned channels (scoped to folder if provided)
    try:
        channels_to_scan = await get_unscanned_channels(user_id, folder_id=scan_folder_id if scan_folder_id else "__unset__")
        if not channels_to_scan:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No unscanned channels found. Please add channels first."
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting unscanned channels: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get unscanned channels: {str(e)}"
        )

    # Check Telegram authorization
    try:
        client = await get_telegram_client(user_id)

        if not client.is_connected():
            await client.connect()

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

    # Create task
    try:
        task_id = scan_manager.create_task(user_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e)  # "Maximum 3 concurrent scans per user"
        )

    # Launch background scanning
    asyncio.create_task(
        process_scan_task(
            task_id=task_id,
            user_id=user_id,
            channels_to_scan=channels_to_scan,
            limit=effective_limit,
            min_subscribers=request.min_subscribers,
            max_subscribers=request.max_subscribers,
            folder_id=scan_folder_id
        )
    )

    return StartScanResponse(
        task_id=task_id,
        websocket_url=f"/api/v1/auto-search/ws/{task_id}",
        channels_to_scan=len(channels_to_scan)
    )


async def process_scan_task(
    task_id: str,
    user_id: str,
    channels_to_scan: List[dict],
    limit: int,
    min_subscribers: Optional[int],
    max_subscribers: Optional[int] = None,
    folder_id: Optional[str] = None
):
    """
    Background scan processing with WebSocket progress updates.

    Algorithm:
    1. For each channel from list (is_scanned=False)
    2. Get similar channels via Telegram API
    3. Filter by min_subscribers
    4. Save with parent_id=current_channel, depth=depth+1
    5. Send progress via WebSocket
    6. Check global limit (20 channels TOTAL)
    7. Check for cancellation
    8. Mark parent channel as is_scanned=True
    """
    await asyncio.sleep(0.5)  # Allow time for WebSocket connection

    try:
        client = await get_telegram_client(user_id)
        if not client.is_connected():
            await client.connect()

        total_found = 0  # GLOBAL counter for found channels
        total_processed = 0

        for parent_channel in channels_to_scan:
            # Check for cancellation
            if scan_manager.is_cancelled(task_id):
                await scan_manager.send_cancelled(task_id, ScanCancelled(
                    task_id=task_id,
                    message="Scan cancelled by user"
                ))
                await scan_manager.cleanup_task(task_id)
                return

            # Check global limit
            if total_found >= limit:
                break

            parent_id = parent_channel["id"]
            parent_username = parent_channel["channel"]
            parent_depth = parent_channel["depth"]

            # Send progress
            await scan_manager.send_progress(task_id, ScanProgressUpdate(
                task_id=task_id,
                found_so_far=total_found,
                current_channel=parent_username,
                total_processed=total_processed,
                message=f"Сканирование @{parent_username}..."
            ))

            # Get similar channels with FloodWaitError handling
            try:
                similar_usernames = await get_similar_channels(client, parent_username)
            except FloodWaitError as e:
                wait_seconds = e.seconds
                await scan_manager.send_progress(task_id, ScanProgressUpdate(
                    task_id=task_id,
                    found_so_far=total_found,
                    current_channel=parent_username,
                    total_processed=total_processed,
                    message=f"Telegram rate limit. Ожидание {wait_seconds}с..."
                ))
                await asyncio.sleep(wait_seconds)
                # Retry
                try:
                    similar_usernames = await get_similar_channels(client, parent_username)
                except Exception as retry_e:
                    logger.error(f"Retry failed for {parent_username}: {retry_e}")
                    similar_usernames = []
            except Exception as e:
                logger.error(f"Error getting similar channels for {parent_username}: {e}")
                similar_usernames = []

            # If 0 channels found -> mark is_scanned=True
            if len(similar_usernames) == 0:
                await mark_as_scanned(parent_id, user_id, True)
                logger.info(f"[SCAN {task_id}] Channel {parent_username}: no similar channels found, marked as scanned")
                total_processed += 1
                continue

            # Track processed vs total similar channels
            processed_similar_count = 0
            total_similar_count = len(similar_usernames)

            # Process similar channels
            for similar_username in similar_usernames:
                if scan_manager.is_cancelled(task_id):
                    break

                # Check global limit
                if total_found >= limit:
                    # Limit reached - break without marking as scanned
                    logger.info(
                        f"[SCAN {task_id}] Channel {parent_username}: "
                        f"limit reached, processed {processed_similar_count}/{total_similar_count} similar channels"
                    )
                    break

                # Get channel info
                try:
                    info = await get_channel_info(client, similar_username)
                except FloodWaitError as e:
                    wait_seconds = e.seconds
                    await scan_manager.send_progress(task_id, ScanProgressUpdate(
                        task_id=task_id,
                        found_so_far=total_found,
                        current_channel=similar_username,
                        total_processed=total_processed,
                        message=f"Telegram rate limit. Ожидание {wait_seconds}с..."
                    ))
                    await asyncio.sleep(wait_seconds)
                    # Retry
                    try:
                        info = await get_channel_info(client, similar_username)
                    except Exception as retry_e:
                        logger.error(f"Retry failed for {similar_username}: {retry_e}")
                        info = None
                except Exception as e:
                    logger.error(f"Error getting info for {similar_username}: {e}")
                    info = None

                if not info:
                    # Count as processed even if failed to get info (avoid infinite retry on broken channels)
                    processed_similar_count += 1
                    continue

                # Filter by min_subscribers
                if min_subscribers and (info.get("subscribers") or 0) < min_subscribers:
                    # Count as processed even if filtered out
                    processed_similar_count += 1
                    continue

                # Filter by max_subscribers
                if max_subscribers and max_subscribers > 0:
                    subs = info.get("subscribers")
                    if subs is not None and subs > max_subscribers:
                        processed_similar_count += 1
                        continue

                # Calculate engagement
                try:
                    entity = await client.get_entity(similar_username)
                    engagement = await calculate_engagement(client, entity)
                except Exception as e:
                    logger.warning(f"Failed to calculate engagement for {similar_username}: {e}")
                    engagement = None

                # Save with hierarchy
                try:
                    result = await upsert_channel(
                        user_id=user_id,
                        channel=info["channel"],
                        title=info.get("title"),
                        description=info.get("description"),
                        subscribers=info.get("subscribers"),
                        last_post_views=info.get("last_post_views"),
                        last_post_date=info.get("last_post_date"),
                        engagement=engagement,
                        source="discovered",
                        parent_id=parent_id,  # HIERARCHY
                        depth=parent_depth + 1,
                        folder_id=folder_id
                    )

                    if result.get("is_new", False):
                        total_found += 1
                        await record_usage(user_id, "channel_search", "auto-search/scan/start")

                        # Send progress
                        await scan_manager.send_progress(task_id, ScanProgressUpdate(
                            task_id=task_id,
                            found_so_far=total_found,
                            current_channel=similar_username,
                            total_processed=total_processed,
                            message=f"Найден @{similar_username} (всего: {total_found})"
                        ))

                    # Successfully processed this similar channel
                    processed_similar_count += 1
                except Exception as e:
                    logger.error(f"Error upserting channel {similar_username}: {e}")
                    # Count as processed even if upsert failed (avoid infinite retry)
                    processed_similar_count += 1

            # Mark parent as scanned ONLY if all similar channels were processed
            if processed_similar_count == total_similar_count:
                await mark_as_scanned(parent_id, user_id, True)
                logger.info(
                    f"[SCAN {task_id}] Channel {parent_username}: "
                    f"fully scanned ({processed_similar_count}/{total_similar_count})"
                )
            else:
                logger.info(
                    f"[SCAN {task_id}] Channel {parent_username}: "
                    f"partially scanned ({processed_similar_count}/{total_similar_count}), "
                    f"will continue on next scan"
                )

            total_processed += 1

        # Completion
        channels_exhausted = total_found < limit

        await scan_manager.send_completed(task_id, ScanCompleted(
            task_id=task_id,
            total_found=total_found,
            channels_exhausted=channels_exhausted,
            message=f"Сканирование завершено. Найдено {total_found} новых каналов."
        ))

        # Cleanup after 5 minutes
        await asyncio.sleep(300)
        await scan_manager.cleanup_task(task_id)

    except Exception as e:
        logger.error(f"[SCAN {task_id}] Error: {e}")
        await scan_manager.send_error(task_id, ScanError(
            task_id=task_id,
            error=str(e),
            error_code="SCAN_ERROR"
        ))
        await scan_manager.cleanup_task(task_id)
