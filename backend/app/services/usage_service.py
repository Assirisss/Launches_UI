"""Usage tracking and rate limiting service."""
import uuid
import logging
from typing import Optional, Dict, Any

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)

# Default limits per usage type
DEFAULT_LIMITS = {
    "llm": {"daily": 100, "monthly": 1500},
    "transcription": {"daily": 2, "monthly": None},
    "channel_search": {"daily": 100, "monthly": None},
}


async def init_usage_tables():
    """Create usage tracking tables."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS api_usage (
                id VARCHAR(255) PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                usage_type VARCHAR(50) NOT NULL,
                endpoint VARCHAR(255) NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')
        await conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_api_usage_user_type_date
            ON api_usage(user_id, usage_type, created_at)
        ''')
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS usage_limits (
                user_id VARCHAR(255) NOT NULL,
                usage_type VARCHAR(50) NOT NULL,
                daily_limit INTEGER,
                monthly_limit INTEGER,
                updated_by VARCHAR(255),
                updated_at TIMESTAMP DEFAULT NOW(),
                PRIMARY KEY (user_id, usage_type),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')
    logger.info("Usage tables initialized")


async def check_quota(user_id: str, usage_type: str) -> Dict[str, Any]:
    """
    Check if user has remaining quota for the given usage type.

    Returns dict with:
        allowed: bool
        daily_used: int
        daily_limit: int | None
        monthly_used: int
        monthly_limit: int | None
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Get custom limits or use defaults
        row = await conn.fetchrow(
            "SELECT daily_limit, monthly_limit FROM usage_limits WHERE user_id = $1 AND usage_type = $2",
            user_id, usage_type
        )
        defaults = DEFAULT_LIMITS.get(usage_type, {"daily": None, "monthly": None})
        if row:
            daily_limit = row["daily_limit"] if row["daily_limit"] is not None else defaults.get("daily")
            monthly_limit = row["monthly_limit"] if row["monthly_limit"] is not None else defaults.get("monthly")
        else:
            daily_limit = defaults.get("daily")
            monthly_limit = defaults.get("monthly")

        # Count daily usage
        daily_used = await conn.fetchval(
            """SELECT COUNT(*) FROM api_usage
               WHERE user_id = $1 AND usage_type = $2
               AND created_at >= date_trunc('day', NOW())""",
            user_id, usage_type
        )

        # Count monthly usage
        monthly_used = await conn.fetchval(
            """SELECT COUNT(*) FROM api_usage
               WHERE user_id = $1 AND usage_type = $2
               AND created_at >= date_trunc('month', NOW())""",
            user_id, usage_type
        )

    # Check limits
    allowed = True
    if daily_limit is not None and daily_used >= daily_limit:
        allowed = False
    if monthly_limit is not None and monthly_used >= monthly_limit:
        allowed = False

    return {
        "allowed": allowed,
        "daily_used": daily_used,
        "daily_limit": daily_limit,
        "monthly_used": monthly_used,
        "monthly_limit": monthly_limit,
    }


async def record_usage(user_id: str, usage_type: str, endpoint: str):
    """Record a single API usage event."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO api_usage (id, user_id, usage_type, endpoint) VALUES ($1, $2, $3, $4)",
            str(uuid.uuid4()), user_id, usage_type, endpoint
        )


async def get_usage_stats(user_id: str) -> Dict[str, Any]:
    """Get usage statistics for the current user (for Settings page)."""
    stats = {}
    for usage_type in DEFAULT_LIMITS:
        quota = await check_quota(user_id, usage_type)
        stats[usage_type] = {
            "daily_used": quota["daily_used"],
            "daily_limit": quota["daily_limit"],
            "monthly_used": quota["monthly_used"],
            "monthly_limit": quota["monthly_limit"],
        }
    return stats


async def set_user_limits(
    user_id: str,
    usage_type: str,
    daily_limit: Optional[int],
    monthly_limit: Optional[int],
    updated_by: str
):
    """Set or update custom limits for a user (admin action)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO usage_limits (user_id, usage_type, daily_limit, monthly_limit, updated_by, updated_at)
               VALUES ($1, $2, $3, $4, $5, NOW())
               ON CONFLICT (user_id, usage_type) DO UPDATE
               SET daily_limit = $3, monthly_limit = $4, updated_by = $5, updated_at = NOW()""",
            user_id, usage_type, daily_limit, monthly_limit, updated_by
        )


async def reset_user_limits(user_id: str, usage_type: str):
    """Remove custom limits for a user, reverting to defaults."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "DELETE FROM usage_limits WHERE user_id = $1 AND usage_type = $2",
            user_id, usage_type
        )


async def get_all_users_usage() -> list:
    """Get usage stats for all users (admin view)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        users = await conn.fetch(
            "SELECT id, username, email, role FROM users ORDER BY username"
        )

    result = []
    for user in users:
        user_data = {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "role": user["role"],
            "usage": {},
        }
        for usage_type in DEFAULT_LIMITS:
            quota = await check_quota(user["id"], usage_type)
            user_data["usage"][usage_type] = {
                "daily_used": quota["daily_used"],
                "daily_limit": quota["daily_limit"],
                "monthly_used": quota["monthly_used"],
                "monthly_limit": quota["monthly_limit"],
            }
        result.append(user_data)
    return result
