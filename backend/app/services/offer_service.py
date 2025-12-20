"""Offer service for database operations with PostgreSQL."""
import uuid
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict
import asyncpg
import logging

# Handle imports - support both direct import and package import
try:
    from backend.app.services.expert_service import get_pool
except ImportError:
    # Fallback for direct file import
    backend_path = Path(__file__).parent.parent.parent
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    from app.services.expert_service import get_pool

logger = logging.getLogger(__name__)


async def init_offers_table():
    """Initialize the offers table if it doesn't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS offers (
                    id VARCHAR(255) PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)
            logger.info("Offers table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing offers table: {e}")
        raise


async def create_offer(title: str, content: str) -> dict:
    """Create a new offer."""
    offer_id = str(uuid.uuid4())
    now = datetime.utcnow()
    
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO offers (id, title, content, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5)
                """,
                offer_id, title, content, now, now
            )
            
            # Fetch the created offer
            row = await conn.fetchrow(
                "SELECT id, title, content, created_at, updated_at FROM offers WHERE id = $1",
                offer_id
            )
            if row:
                return {
                    "id": row["id"],
                    "title": row["title"],
                    "content": row["content"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
        raise Exception("Failed to retrieve created offer")
    except Exception as e:
        logger.error(f"Error creating offer: {e}")
        raise


async def get_offer(offer_id: str) -> Optional[dict]:
    """Get an offer by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, title, content, created_at, updated_at FROM offers WHERE id = $1",
                offer_id
            )
            if row:
                return {
                    "id": row["id"],
                    "title": row["title"],
                    "content": row["content"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting offer: {e}")
        raise


async def list_offers() -> List[dict]:
    """List all offers."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, title, content, created_at, updated_at FROM offers ORDER BY created_at DESC"
            )
            return [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "content": row["content"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing offers: {e}")
        raise


async def update_offer(
    offer_id: str, 
    title: Optional[str] = None, 
    content: Optional[str] = None
) -> Optional[dict]:
    """Update an offer."""
    now = datetime.utcnow()
    
    # Build update query dynamically
    updates = []
    params = []
    param_num = 1
    
    if title is not None:
        updates.append(f"title = ${param_num}")
        params.append(title)
        param_num += 1
    
    if content is not None:
        updates.append(f"content = ${param_num}")
        params.append(content)
        param_num += 1
    
    if not updates:
        # No updates to make, just return the current offer
        return await get_offer(offer_id)
    
    updates.append(f"updated_at = ${param_num}")
    params.append(now)
    param_num += 1
    
    # Add offer_id as last parameter
    params.append(offer_id)
    
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = f"UPDATE offers SET {', '.join(updates)} WHERE id = ${param_num}"
            await conn.execute(query, *params)
            
            # Return updated offer
            return await get_offer(offer_id)
    except Exception as e:
        logger.error(f"Error updating offer: {e}")
        raise


async def delete_offer(offer_id: str) -> bool:
    """Delete an offer."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute("DELETE FROM offers WHERE id = $1", offer_id)
            # result is a string like "DELETE 1", extract the number
            deleted_count = int(result.split()[-1]) if result else 0
            return deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting offer: {e}")
        raise


