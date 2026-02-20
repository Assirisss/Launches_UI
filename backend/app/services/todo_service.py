"""Todo service for workspace todo list."""
import uuid
import logging
from datetime import datetime
from typing import List, Optional

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)


async def init_todos_table():
    """Initialize the workspace_todos table."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS workspace_todos (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    title TEXT NOT NULL,
                    completed BOOLEAN NOT NULL DEFAULT FALSE,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_workspace_todos_user_id
                ON workspace_todos(user_id)
            """)
            logger.info("workspace_todos table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing workspace_todos table: {e}")
        raise


async def create_todo(user_id: str, title: str) -> dict:
    """Create a new todo item."""
    todo_id = str(uuid.uuid4())
    now = datetime.utcnow()

    pool = await get_pool()
    async with pool.acquire() as conn:
        # Get current max sort_order for user
        max_order = await conn.fetchval(
            "SELECT COALESCE(MAX(sort_order), -1) FROM workspace_todos WHERE user_id = $1",
            user_id
        )
        sort_order = (max_order or 0) + 1

        await conn.execute(
            """
            INSERT INTO workspace_todos (id, user_id, title, completed, sort_order, created_at, updated_at)
            VALUES ($1, $2, $3, FALSE, $4, $5, $6)
            """,
            todo_id, user_id, title, sort_order, now, now
        )
        row = await conn.fetchrow(
            "SELECT * FROM workspace_todos WHERE id = $1", todo_id
        )
        return dict(row)


async def get_todos(user_id: str) -> List[dict]:
    """Get all todos for a user, ordered by sort_order then created_at."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT * FROM workspace_todos
            WHERE user_id = $1
            ORDER BY sort_order ASC, created_at ASC
            """,
            user_id
        )
        return [dict(row) for row in rows]


async def update_todo(todo_id: str, user_id: str, title: Optional[str] = None,
                      completed: Optional[bool] = None, sort_order: Optional[int] = None) -> Optional[dict]:
    """Update a todo item."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        existing = await conn.fetchrow(
            "SELECT * FROM workspace_todos WHERE id = $1 AND user_id = $2",
            todo_id, user_id
        )
        if not existing:
            return None

        new_title = title if title is not None else existing["title"]
        new_completed = completed if completed is not None else existing["completed"]
        new_sort_order = sort_order if sort_order is not None else existing["sort_order"]
        now = datetime.utcnow()

        await conn.execute(
            """
            UPDATE workspace_todos
            SET title = $1, completed = $2, sort_order = $3, updated_at = $4
            WHERE id = $5 AND user_id = $6
            """,
            new_title, new_completed, new_sort_order, now, todo_id, user_id
        )
        row = await conn.fetchrow(
            "SELECT * FROM workspace_todos WHERE id = $1", todo_id
        )
        return dict(row) if row else None


async def delete_todo(todo_id: str, user_id: str) -> bool:
    """Delete a todo item."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM workspace_todos WHERE id = $1 AND user_id = $2",
            todo_id, user_id
        )
        deleted = int(result.split()[-1]) if result else 0
        return deleted > 0


async def toggle_todo(todo_id: str, user_id: str) -> Optional[dict]:
    """Toggle the completed state of a todo item."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        existing = await conn.fetchrow(
            "SELECT * FROM workspace_todos WHERE id = $1 AND user_id = $2",
            todo_id, user_id
        )
        if not existing:
            return None

        now = datetime.utcnow()
        await conn.execute(
            """
            UPDATE workspace_todos
            SET completed = NOT completed, updated_at = $1
            WHERE id = $2 AND user_id = $3
            """,
            now, todo_id, user_id
        )
        row = await conn.fetchrow(
            "SELECT * FROM workspace_todos WHERE id = $1", todo_id
        )
        return dict(row) if row else None
