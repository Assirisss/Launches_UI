"""Presentation service for database operations with PostgreSQL."""
import uuid
import json
import logging
from datetime import datetime
from typing import Optional, List, Any

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)


async def init_presentations_table():
    """Initialize presentations and templates tables."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS presentations (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    title VARCHAR(255) NOT NULL DEFAULT 'Без названия',
                    slides_data JSONB NOT NULL DEFAULT '[]'::jsonb,
                    thumbnail TEXT,
                    is_shared BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                )
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_presentations_user_id ON presentations(user_id)
            """)

            # Migration: add is_shared column for existing installs
            await conn.execute("""
                ALTER TABLE presentations ADD COLUMN IF NOT EXISTS is_shared BOOLEAN DEFAULT FALSE
            """)

            await conn.execute("""
                CREATE TABLE IF NOT EXISTS presentation_templates (
                    id VARCHAR(255) PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    slides_data JSONB NOT NULL DEFAULT '[]'::jsonb,
                    thumbnail TEXT,
                    created_by VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """)
            logger.info("Presentations tables initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing presentations tables: {e}")
        raise


def _parse_slides_data(raw) -> list:
    """Parse slides_data from DB — may be str or list."""
    if isinstance(raw, str):
        return json.loads(raw)
    if isinstance(raw, list):
        return raw
    return []


def _row_to_dict(row) -> dict:
    """Convert a DB row to a presentation dict."""
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "title": row["title"],
        "slides_data": _parse_slides_data(row["slides_data"]),
        "thumbnail": row["thumbnail"],
        "is_shared": row.get("is_shared", False),
        "group_id": row.get("group_id"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


async def create_presentation(user_id: str, title: str = "Без названия", slides_data: Optional[List[Any]] = None) -> dict:
    """Create a new presentation."""
    pres_id = str(uuid.uuid4())
    now = datetime.utcnow()
    data = json.dumps(slides_data or [{"objects": [], "background": "#ffffff"}])

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO presentations (id, user_id, title, slides_data, created_at, updated_at)
                VALUES ($1, $2, $3, $4::jsonb, $5, $6)
                """,
                pres_id, user_id, title, data, now, now
            )
            row = await conn.fetchrow(
                "SELECT * FROM presentations WHERE id = $1",
                pres_id
            )
            return _row_to_dict(row)
    except Exception as e:
        logger.error(f"Error creating presentation: {e}")
        raise


async def get_presentation(pres_id: str, user_id: str) -> Optional[dict]:
    """Get a presentation by ID for a specific user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM presentations WHERE id = $1 AND user_id = $2",
                pres_id, user_id
            )
            if row:
                return _row_to_dict(row)
            return None
    except Exception as e:
        logger.error(f"Error getting presentation: {e}")
        raise


async def list_presentations(user_id: str) -> List[dict]:
    """List all presentations for a user."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, user_id, title, thumbnail, is_shared, created_at, updated_at FROM presentations WHERE user_id = $1 ORDER BY updated_at DESC",
                user_id
            )
            return [
                {
                    "id": row["id"],
                    "user_id": row["user_id"],
                    "title": row["title"],
                    "thumbnail": row["thumbnail"],
                    "is_shared": row.get("is_shared", False),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing presentations: {e}")
        raise


async def update_presentation(pres_id: str, user_id: str, title: Optional[str] = None, slides_data: Optional[List[Any]] = None, thumbnail: Optional[str] = None) -> Optional[dict]:
    """Update a presentation."""
    now = datetime.utcnow()
    updates = []
    params = []
    param_num = 1

    if title is not None:
        updates.append(f"title = ${param_num}")
        params.append(title)
        param_num += 1

    if slides_data is not None:
        updates.append(f"slides_data = ${param_num}::jsonb")
        params.append(json.dumps(slides_data))
        param_num += 1

    if thumbnail is not None:
        updates.append(f"thumbnail = ${param_num}")
        params.append(thumbnail)
        param_num += 1

    if not updates:
        return await get_presentation(pres_id, user_id)

    updates.append(f"updated_at = ${param_num}")
    params.append(now)
    param_num += 1

    params.append(pres_id)
    params.append(user_id)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = f"UPDATE presentations SET {', '.join(updates)} WHERE id = ${param_num} AND user_id = ${param_num + 1}"
            await conn.execute(query, *params)
            return await get_presentation(pres_id, user_id)
    except Exception as e:
        logger.error(f"Error updating presentation: {e}")
        raise


async def delete_presentation(pres_id: str, user_id: str) -> bool:
    """Delete a presentation."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM presentations WHERE id = $1 AND user_id = $2",
                pres_id, user_id
            )
            deleted_count = int(result.split()[-1]) if result else 0
            return deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting presentation: {e}")
        raise


async def toggle_shared(pres_id: str, user_id: str, is_shared: bool, group_id: Optional[str] = None) -> Optional[dict]:
    """Toggle shared status of a presentation (admin only, own presentations).
    When sharing, sets the group_id so only group members can see it."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "UPDATE presentations SET is_shared = $1, group_id = $2, updated_at = NOW() WHERE id = $3 AND user_id = $4",
                is_shared, group_id if is_shared else None, pres_id, user_id
            )
            updated_count = int(result.split()[-1]) if result else 0
            if updated_count == 0:
                return None
            row = await conn.fetchrow(
                "SELECT * FROM presentations WHERE id = $1 AND user_id = $2",
                pres_id, user_id
            )
            return _row_to_dict(row) if row else None
    except Exception as e:
        logger.error(f"Error toggling shared: {e}")
        raise


async def list_shared_presentations(group_id: Optional[str] = None) -> List[dict]:
    """List shared presentations. If group_id provided, shows group-specific + global shared."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if group_id:
                rows = await conn.fetch(
                    "SELECT id, user_id, title, thumbnail, is_shared, created_at, updated_at FROM presentations WHERE is_shared = true AND (group_id IS NULL OR group_id = $1) ORDER BY updated_at DESC",
                    group_id
                )
            else:
                rows = await conn.fetch(
                    "SELECT id, user_id, title, thumbnail, is_shared, created_at, updated_at FROM presentations WHERE is_shared = true AND group_id IS NULL ORDER BY updated_at DESC"
                )
            return [
                {
                    "id": row["id"],
                    "user_id": row["user_id"],
                    "title": row["title"],
                    "thumbnail": row["thumbnail"],
                    "is_shared": row.get("is_shared", False),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing shared presentations: {e}")
        raise


async def get_shared_presentation(pres_id: str, group_id: Optional[str] = None) -> Optional[dict]:
    """Get a shared presentation by ID. Checks group access if group_id provided."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if group_id:
                row = await conn.fetchrow(
                    "SELECT * FROM presentations WHERE id = $1 AND is_shared = true AND (group_id IS NULL OR group_id = $2)",
                    pres_id, group_id
                )
            else:
                row = await conn.fetchrow(
                    "SELECT * FROM presentations WHERE id = $1 AND is_shared = true AND group_id IS NULL",
                    pres_id
                )
            if row:
                return _row_to_dict(row)
            return None
    except Exception as e:
        logger.error(f"Error getting shared presentation: {e}")
        raise


# --- Templates ---

def _template_row_to_dict(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "slides_data": _parse_slides_data(row["slides_data"]),
        "thumbnail": row["thumbnail"],
        "created_by": row["created_by"],
        "created_at": row["created_at"],
    }


async def create_template(title: str, slides_data: List[Any], created_by: str, thumbnail: Optional[str] = None, group_id: Optional[str] = None) -> dict:
    """Create a presentation template (admin only). Scoped to group if group_id provided."""
    tmpl_id = str(uuid.uuid4())
    now = datetime.utcnow()
    data = json.dumps(slides_data)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO presentation_templates (id, title, slides_data, thumbnail, created_by, group_id, created_at)
                VALUES ($1, $2, $3::jsonb, $4, $5, $6, $7)
                """,
                tmpl_id, title, data, thumbnail, created_by, group_id, now
            )
            row = await conn.fetchrow(
                "SELECT * FROM presentation_templates WHERE id = $1",
                tmpl_id
            )
            return _template_row_to_dict(row)
    except Exception as e:
        logger.error(f"Error creating template: {e}")
        raise


async def list_templates(group_id: Optional[str] = None) -> List[dict]:
    """List templates. If group_id provided, shows group-specific + global templates."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if group_id:
                rows = await conn.fetch(
                    "SELECT * FROM presentation_templates WHERE group_id IS NULL OR group_id = $1 ORDER BY created_at DESC",
                    group_id
                )
            else:
                rows = await conn.fetch(
                    "SELECT * FROM presentation_templates WHERE group_id IS NULL ORDER BY created_at DESC"
                )
            return [_template_row_to_dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Error listing templates: {e}")
        raise


async def delete_template(tmpl_id: str) -> bool:
    """Delete a template."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM presentation_templates WHERE id = $1",
                tmpl_id
            )
            deleted_count = int(result.split()[-1]) if result else 0
            return deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting template: {e}")
        raise
