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
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT
                t.usage_type,
                COALESCE(ul.daily_limit, NULL) AS custom_daily_limit,
                COALESCE(ul.monthly_limit, NULL) AS custom_monthly_limit,
                COALESCE(daily.cnt, 0) AS daily_used,
                COALESCE(monthly.cnt, 0) AS monthly_used
            FROM (VALUES ('llm'), ('transcription'), ('channel_search')) AS t(usage_type)
            LEFT JOIN usage_limits ul ON ul.user_id = $1 AND ul.usage_type = t.usage_type
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS cnt FROM api_usage a
                WHERE a.user_id = $1 AND a.usage_type = t.usage_type
                AND a.created_at >= date_trunc('day', NOW())
            ) daily ON true
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS cnt FROM api_usage a
                WHERE a.user_id = $1 AND a.usage_type = t.usage_type
                AND a.created_at >= date_trunc('month', NOW())
            ) monthly ON true
        """, user_id)

    stats = {}
    for row in rows:
        usage_type = row["usage_type"]
        defaults = DEFAULT_LIMITS.get(usage_type, {"daily": None, "monthly": None})
        daily_limit = row["custom_daily_limit"] if row["custom_daily_limit"] is not None else defaults.get("daily")
        monthly_limit = row["custom_monthly_limit"] if row["custom_monthly_limit"] is not None else defaults.get("monthly")
        stats[usage_type] = {
            "daily_used": row["daily_used"],
            "daily_limit": daily_limit,
            "monthly_used": row["monthly_used"],
            "monthly_limit": monthly_limit,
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


async def set_bulk_limits(
    usage_type: str,
    daily_limit: Optional[int],
    monthly_limit: Optional[int],
    updated_by: str,
):
    """Set limits for ALL users at once (super_admin action)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO usage_limits (user_id, usage_type, daily_limit, monthly_limit, updated_by, updated_at)
               SELECT id, $1, $2, $3, $4, NOW() FROM users
               ON CONFLICT (user_id, usage_type) DO UPDATE
               SET daily_limit = $2, monthly_limit = $3, updated_by = $4, updated_at = NOW()""",
            usage_type, daily_limit, monthly_limit, updated_by
        )


async def get_all_users_usage() -> list:
    """Get usage stats for all users (admin view)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT
                u.id, u.username, u.email, u.role,
                t.usage_type,
                COALESCE(ul.daily_limit, NULL) AS custom_daily_limit,
                COALESCE(ul.monthly_limit, NULL) AS custom_monthly_limit,
                COALESCE(daily.cnt, 0) AS daily_used,
                COALESCE(monthly.cnt, 0) AS monthly_used
            FROM users u
            CROSS JOIN (VALUES ('llm'), ('transcription'), ('channel_search')) AS t(usage_type)
            LEFT JOIN usage_limits ul ON ul.user_id = u.id AND ul.usage_type = t.usage_type
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS cnt FROM api_usage a
                WHERE a.user_id = u.id AND a.usage_type = t.usage_type
                AND a.created_at >= date_trunc('day', NOW())
            ) daily ON true
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS cnt FROM api_usage a
                WHERE a.user_id = u.id AND a.usage_type = t.usage_type
                AND a.created_at >= date_trunc('month', NOW())
            ) monthly ON true
            ORDER BY u.username, t.usage_type
        """)

    users_map = {}
    for row in rows:
        uid = row["id"]
        if uid not in users_map:
            users_map[uid] = {
                "id": uid,
                "username": row["username"],
                "email": row["email"],
                "role": row["role"],
                "usage": {},
            }
        usage_type = row["usage_type"]
        defaults = DEFAULT_LIMITS.get(usage_type, {"daily": None, "monthly": None})
        daily_limit = row["custom_daily_limit"] if row["custom_daily_limit"] is not None else defaults.get("daily")
        monthly_limit = row["custom_monthly_limit"] if row["custom_monthly_limit"] is not None else defaults.get("monthly")
        users_map[uid]["usage"][usage_type] = {
            "daily_used": row["daily_used"],
            "daily_limit": daily_limit,
            "monthly_used": row["monthly_used"],
            "monthly_limit": monthly_limit,
        }
    return list(users_map.values())
