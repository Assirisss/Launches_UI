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


class StartScanRequest(BaseModel):
    """Request to start a scan."""
    limit: int = Field(default=20, ge=1, le=50)
    min_subscribers: Optional[int] = None


class StartScanResponse(BaseModel):
    """Response when starting a scan."""
    task_id: str
    websocket_url: str
    channels_to_scan: int


class ChannelsListResponse(BaseModel):
    """Response containing list of channels."""
    channels: List[ChannelResponse]
    total: int
