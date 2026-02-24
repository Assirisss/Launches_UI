"""Funnel (CRM) service for database operations with PostgreSQL."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional, List
import logging

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)


def _row_to_dict(row) -> dict:
    """Convert asyncpg Record to dict, casting Decimal to float."""
    d = dict(row)
    if d.get("purchase_amount") is not None:
        d["purchase_amount"] = float(d["purchase_amount"])
    return d


async def init_funnel_table():
    """Initialize the funnel_contacts table."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS funnel_contacts (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    name TEXT NOT NULL,
                    contact TEXT,
                    telegram TEXT,
                    stage VARCHAR(20) NOT NULL DEFAULT 'lead',
                    purchase_amount NUMERIC(12,2),
                    notes TEXT,
                    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
                )
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_funnel_contacts_user_id
                ON funnel_contacts(user_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_funnel_contacts_stage
                ON funnel_contacts(user_id, stage)
            """)
            logger.info("funnel_contacts table initialized")
    except Exception as e:
        logger.error(f"Error initializing funnel_contacts table: {e}")
        raise


async def create_contact(user_id: str, name: str, contact: Optional[str] = None,
                         telegram: Optional[str] = None, notes: Optional[str] = None) -> dict:
    """Create a new funnel contact."""
    contact_id = str(uuid.uuid4())
    now = datetime.utcnow()
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO funnel_contacts (id, user_id, name, contact, telegram, notes, stage, created_at, updated_at)
                   VALUES ($1, $2, $3, $4, $5, $6, 'lead', $7, $8)""",
                contact_id, user_id, name, contact, telegram, notes, now, now
            )
            row = await conn.fetchrow(
                "SELECT * FROM funnel_contacts WHERE id = $1", contact_id
            )
            return _row_to_dict(row)
    except Exception as e:
        logger.error(f"Error creating funnel contact: {e}")
        raise


async def get_contacts(user_id: str, stage: Optional[str] = None) -> List[dict]:
    """Get contacts for a user, optionally filtered by stage."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if stage:
                rows = await conn.fetch(
                    "SELECT * FROM funnel_contacts WHERE user_id = $1 AND stage = $2 ORDER BY created_at DESC",
                    user_id, stage
                )
            else:
                rows = await conn.fetch(
                    "SELECT * FROM funnel_contacts WHERE user_id = $1 ORDER BY created_at DESC",
                    user_id
                )
            return [_row_to_dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Error getting funnel contacts: {e}")
        raise


async def update_contact(contact_id: str, user_id: str, name: Optional[str] = None,
                         contact: Optional[str] = None, telegram: Optional[str] = None,
                         notes: Optional[str] = None) -> Optional[dict]:
    """Update a funnel contact."""
    updates = []
    params = []
    param_num = 1

    for field_name, value in [("name", name), ("contact", contact), ("telegram", telegram), ("notes", notes)]:
        if value is not None:
            updates.append(f"{field_name} = ${param_num}")
            params.append(value)
            param_num += 1

    if not updates:
        return await _get_contact(contact_id, user_id)

    updates.append(f"updated_at = ${param_num}")
    params.append(datetime.utcnow())
    param_num += 1

    params.append(contact_id)
    params.append(user_id)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = f"UPDATE funnel_contacts SET {', '.join(updates)} WHERE id = ${param_num} AND user_id = ${param_num + 1}"
            result = await conn.execute(query, *params)
            if result == "UPDATE 0":
                return None
            return await _get_contact(contact_id, user_id)
    except Exception as e:
        logger.error(f"Error updating funnel contact: {e}")
        raise


async def delete_contact(contact_id: str, user_id: str) -> bool:
    """Delete a funnel contact."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM funnel_contacts WHERE id = $1 AND user_id = $2",
                contact_id, user_id
            )
            return int(result.split()[-1]) > 0
    except Exception as e:
        logger.error(f"Error deleting funnel contact: {e}")
        raise


async def promote_to_purchased(contact_id: str, user_id: str, purchase_amount: float) -> Optional[dict]:
    """Promote a contact to 'purchased' stage."""
    now = datetime.utcnow()
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """UPDATE funnel_contacts
                   SET stage = 'purchased', purchase_amount = $1, updated_at = $2
                   WHERE id = $3 AND user_id = $4""",
                Decimal(str(purchase_amount)), now, contact_id, user_id
            )
            if result == "UPDATE 0":
                return None
            return await _get_contact(contact_id, user_id)
    except Exception as e:
        logger.error(f"Error promoting funnel contact: {e}")
        raise


async def revert_to_lead(contact_id: str, user_id: str) -> Optional[dict]:
    """Revert a contact back to 'lead' stage."""
    now = datetime.utcnow()
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """UPDATE funnel_contacts
                   SET stage = 'lead', purchase_amount = NULL, updated_at = $1
                   WHERE id = $2 AND user_id = $3""",
                now, contact_id, user_id
            )
            if result == "UPDATE 0":
                return None
            return await _get_contact(contact_id, user_id)
    except Exception as e:
        logger.error(f"Error reverting funnel contact: {e}")
        raise


async def get_stats(user_id: str) -> dict:
    """Get funnel statistics for a user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """SELECT
                       COUNT(*) AS total,
                       COUNT(*) FILTER (WHERE stage = 'purchased') AS purchased,
                       COALESCE(SUM(purchase_amount) FILTER (WHERE stage = 'purchased'), 0) AS revenue
                   FROM funnel_contacts
                   WHERE user_id = $1""",
                user_id
            )
            total = row["total"]
            purchased = row["purchased"]
            not_purchased = total - purchased
            conversion = (purchased / total * 100) if total > 0 else 0.0
            return {
                "total_leads": total,
                "total_purchased": purchased,
                "conversion_rate": round(conversion, 1),
                "total_revenue": float(row["revenue"]),
                "not_purchased_count": not_purchased,
            }
    except Exception as e:
        logger.error(f"Error getting funnel stats: {e}")
        raise


async def _get_contact(contact_id: str, user_id: str) -> Optional[dict]:
    """Internal helper to fetch a single contact."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM funnel_contacts WHERE id = $1 AND user_id = $2",
            contact_id, user_id
        )
        return _row_to_dict(row) if row else None
