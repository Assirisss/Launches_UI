"""Auto-search models for WebSocket and API."""
from enum import Enum
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class ScanStatus(str, Enum):
    """Scan statuses for UI visualization."""
    UNSCANNED = "unscanned"  # Gray circle
    SCANNING = "scanning"    # Blinking circle
    SCANNED = "scanned"      # Green circle


# --- Folder models ---

class FolderCreate(BaseModel):
    """Request to create a folder."""
    name: str = Field(..., min_length=1, max_length=255)
    color: Optional[str] = None


class FolderUpdate(BaseModel):
    """Request to update a folder."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    color: Optional[str] = None
    position: Optional[int] = None


class FolderResponse(BaseModel):
    """Folder response model."""
    id: str
    name: str
    color: Optional[str] = None
    position: int = 0
    channel_count: int = 0
    created_at: datetime
    updated_at: datetime


# --- Channel models ---

class ChannelResponse(BaseModel):
    """Channel model with hierarchy support."""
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

    # Hierarchy fields
    parent_id: Optional[str] = None
    depth: int = 0
    is_scanned: bool = False

    # Folder
    folder_id: Optional[str] = None

    created_at: datetime
    updated_at: datetime


class ScanProgressUpdate(BaseModel):
    """WebSocket: scan progress update."""
    type: str = "progress"
    task_id: str
    status: str = "processing"
    found_so_far: int = 0
    current_channel: Optional[str] = None
    total_processed: int = 0
    message: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ScanCompleted(BaseModel):
    """WebSocket: scan completion message."""
    type: str = "completed"
    task_id: str
    total_found: int
    channels_exhausted: bool = False
    message: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ScanError(BaseModel):
    """WebSocket: error message."""
    type: str = "error"
    task_id: str
    error: str
    error_code: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ScanCancelled(BaseModel):
    """WebSocket: cancellation message."""
    type: str = "cancelled"
    task_id: str
    message: str = "Scan cancelled by user"
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class AddChannelRequest(BaseModel):
    """Request to add a channel."""
    channel: str
    folder_id: Optional[str] = None


class StartScanRequest(BaseModel):
    """Request to start a scan."""
    limit: int = Field(default=20, ge=1, le=50)
    min_subscribers: Optional[int] = None
    max_subscribers: Optional[int] = None
    folder_id: Optional[str] = None


class StartScanResponse(BaseModel):
    """Response when starting a scan."""
    task_id: str
    websocket_url: str
    channels_to_scan: int


class ChannelsListResponse(BaseModel):
    """Response containing list of channels."""
    channels: List[ChannelResponse]
    total: int
