"""Data models for documents and chunks"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from datetime import datetime


class Chunk(BaseModel):
    """Represents a text chunk with metadata"""

    text: str = Field(..., description="Chunk text content")
    chunk_index: int = Field(..., description="Index of chunk in the document")
    start_token: int = Field(..., description="Start token position")
    end_token: int = Field(..., description="End token position")
    book_id: str = Field(..., description="Book identifier")
    book_title: Optional[str] = Field(None, description="Book title")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class Book(BaseModel):
    """Represents a book document"""

    id: str = Field(..., description="Unique book identifier")
    title: str = Field(..., description="Book title")
    content: str = Field(..., description="Book text content")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")


class SearchResult(BaseModel):
    """Search result from Qdrant"""

    chunk_id: str = Field(..., description="Chunk identifier")
    text: str = Field(..., description="Chunk text")
    score: float = Field(..., description="Similarity score")
    book_id: str = Field(..., description="Book identifier")
    book_title: Optional[str] = Field(None, description="Book title")
    chunk_index: int = Field(..., description="Chunk index")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

