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
                    user_id VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # Add user_id column if it doesn't exist (for existing databases)
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                                   WHERE table_name='offers' AND column_name='user_id') THEN
                        ALTER TABLE offers ADD COLUMN user_id VARCHAR(255);
                    END IF;
                END $$;
            """)

            # Create index on user_id for faster queries
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_offers_user_id ON offers(user_id)
            """)

            logger.info("Offers table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing offers table: {e}")
        raise


async def create_offer(title: str, content: str, user_id: str) -> dict:
    """Create a new offer."""
    offer_id = str(uuid.uuid4())
    now = datetime.utcnow()

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO offers (id, title, content, user_id, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                offer_id, title, content, user_id, now, now
            )

            # Fetch the created offer
            row = await conn.fetchrow(
                "SELECT id, title, content, user_id, created_at, updated_at FROM offers WHERE id = $1",
                offer_id
            )
            if row:
                return {
                    "id": row["id"],
                    "title": row["title"],
                    "content": row["content"],
                    "user_id": row["user_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
        raise Exception("Failed to retrieve created offer")
    except Exception as e:
        logger.error(f"Error creating offer: {e}")
        raise


async def get_offer(offer_id: str, user_id: str) -> Optional[dict]:
    """Get an offer by ID for a specific user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, title, content, user_id, created_at, updated_at FROM offers WHERE id = $1 AND user_id = $2",
                offer_id, user_id
            )
            if row:
                return {
                    "id": row["id"],
                    "title": row["title"],
                    "content": row["content"],
                    "user_id": row["user_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting offer: {e}")
        raise


async def list_offers(user_id: str) -> List[dict]:
    """List all offers for a specific user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, title, content, user_id, created_at, updated_at FROM offers WHERE user_id = $1 ORDER BY created_at DESC",
                user_id
            )
            return [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "content": row["content"],
                    "user_id": row["user_id"],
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
    user_id: str,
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
        return await get_offer(offer_id, user_id)

    updates.append(f"updated_at = ${param_num}")
    params.append(now)
    param_num += 1

    # Add offer_id and user_id as last parameters
    params.append(offer_id)
    params.append(user_id)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = f"UPDATE offers SET {', '.join(updates)} WHERE id = ${param_num} AND user_id = ${param_num + 1}"
            await conn.execute(query, *params)

            # Return updated offer
            return await get_offer(offer_id, user_id)
    except Exception as e:
        logger.error(f"Error updating offer: {e}")
        raise


async def delete_offer(offer_id: str, user_id: str) -> bool:
    """Delete an offer."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute("DELETE FROM offers WHERE id = $1 AND user_id = $2", offer_id, user_id)
            # result is a string like "DELETE 1", extract the number
            deleted_count = int(result.split()[-1]) if result else 0
            return deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting offer: {e}")
        raise

