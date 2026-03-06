"""Rate limiting service for login attempts."""
import uuid
from datetime import datetime, timedelta
from typing import Optional, Tuple
import logging

logger = logging.getLogger(__name__)

# Reuse the same pool from expert_service
from backend.app.services.expert_service import get_pool

# Rate limiting configuration
MAX_ATTEMPTS = 5  # lockout triggers every N failed attempts
LOCKOUT_DURATIONS = [5, 5, 10]  # minutes per lockout cycle (last value repeats)


def _get_lockout_minutes(attempt_count: int) -> int:
    """Get lockout duration based on total failed attempts."""
    cycle = (attempt_count // MAX_ATTEMPTS) - 1  # 0-indexed cycle number
    if cycle < len(LOCKOUT_DURATIONS):
        return LOCKOUT_DURATIONS[cycle]
    return LOCKOUT_DURATIONS[-1]  # repeat last value


async def init_login_attempts_table():
    """Initialize the login_attempts table if it doesn't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS login_attempts (
                    id VARCHAR(255) PRIMARY KEY,
                    identifier VARCHAR(255) NOT NULL,
                    ip_address VARCHAR(45) NOT NULL,
                    attempt_count INTEGER NOT NULL DEFAULT 1,
                    blocked_until TIMESTAMP NULL,
                    last_attempt_at TIMESTAMP NOT NULL,
                    created_at TIMESTAMP NOT NULL
                )
            """)

            # Create indexes for fast lookups
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_login_attempts_identifier 
                ON login_attempts(identifier)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_login_attempts_ip 
                ON login_attempts(ip_address)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_login_attempts_blocked 
                ON login_attempts(blocked_until)
            """)

            logger.info("Login attempts table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing login_attempts table: {e}")
        raise


async def check_rate_limit(identifier: str, ip_address: str) -> Tuple[bool, Optional[datetime]]:
    """
    Check if login attempts are rate limited for the given identifier or IP.

    Args:
        identifier: Email address
        ip_address: IP address of the client

    Returns:
        Tuple of (is_blocked, blocked_until_time)
        - is_blocked: True if access is blocked
        - blocked_until_time: Timestamp when the block will be lifted (None if not blocked)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()

            # Check both identifier and IP address
            rows = await conn.fetch("""
                SELECT identifier, ip_address, attempt_count, blocked_until
                FROM login_attempts
                WHERE (identifier = $1 OR ip_address = $2)
                AND blocked_until IS NOT NULL
                AND blocked_until > $3
                ORDER BY blocked_until DESC
                LIMIT 1
            """, identifier, ip_address, now)

            if rows:
                row = rows[0]
                logger.warning(
                    f"Login blocked for identifier={identifier}, ip={ip_address}, "
                    f"blocked_until={row['blocked_until']}"
                )
                return True, row['blocked_until']

            return False, None

    except Exception as e:
        logger.error(f"Error checking rate limit: {e}")
        # Fail open - don't block on database errors
        return False, None


async def record_failed_attempt(identifier: str, ip_address: str) -> None:
    """
    Record a failed login attempt and apply rate limiting if necessary.

    Args:
        identifier: Email address
        ip_address: IP address of the client
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()

            # Check for existing attempts (separate for identifier and IP)
            for key_type, key_value in [("identifier", identifier), ("ip_address", ip_address)]:
                row = await conn.fetchrow(f"""
                    SELECT id, attempt_count, blocked_until
                    FROM login_attempts
                    WHERE {key_type} = $1
                    ORDER BY last_attempt_at DESC
                    LIMIT 1
                """, key_value)

                if row:
                    # Update existing record
                    attempt_count = row['attempt_count'] + 1
                    blocked_until = None

                    # Apply lockout at every MAX_ATTEMPTS boundary
                    if attempt_count >= MAX_ATTEMPTS and attempt_count % MAX_ATTEMPTS == 0:
                        lockout_minutes = _get_lockout_minutes(attempt_count)
                        blocked_until = now + timedelta(minutes=lockout_minutes)
                        logger.warning(
                            f"Max login attempts reached for {key_type}={key_value}. "
                            f"Blocking for {lockout_minutes}min until {blocked_until}"
                        )

                    await conn.execute("""
                        UPDATE login_attempts
                        SET attempt_count = $1,
                            blocked_until = $2,
                            last_attempt_at = $3
                        WHERE id = $4
                    """, attempt_count, blocked_until, now, row['id'])

                else:
                    # Create new record
                    record_id = str(uuid.uuid4())
                    await conn.execute("""
                        INSERT INTO login_attempts 
                        (id, identifier, ip_address, attempt_count, blocked_until, last_attempt_at, created_at)
                        VALUES ($1, $2, $3, $4, $5, $6, $7)
                    """, record_id, identifier, ip_address, 1, None, now, now)

                logger.info(f"Recorded failed login attempt for {key_type}={key_value}")

    except Exception as e:
        logger.error(f"Error recording failed attempt: {e}")
        # Don't raise - we don't want rate limiting errors to prevent login attempts


async def clear_rate_limit(identifier: str, ip_address: str) -> None:
    """
    Clear rate limiting records after successful login.

    Args:
        identifier: Email address
        ip_address: IP address of the client
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Delete all records for this identifier and IP
            await conn.execute("""
                DELETE FROM login_attempts
                WHERE identifier = $1 OR ip_address = $2
            """, identifier, ip_address)

            logger.info(f"Cleared rate limit records for identifier={identifier}, ip={ip_address}")

    except Exception as e:
        logger.error(f"Error clearing rate limit: {e}")
        # Don't raise - we don't want clearing errors to prevent login


async def cleanup_old_attempts(hours: int = 24) -> int:
    """
    Clean up old login attempt records (optional maintenance function).

    Args:
        hours: Delete records older than this many hours

    Returns:
        Number of records deleted
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            cutoff = datetime.utcnow() - timedelta(hours=hours)

            result = await conn.execute("""
                DELETE FROM login_attempts
                WHERE last_attempt_at < $1
            """, cutoff)

            # Extract number of rows deleted from the result
            deleted_count = int(result.split()[-1]) if result else 0
            logger.info(f"Cleaned up {deleted_count} old login attempt records")
            return deleted_count

    except Exception as e:
        logger.error(f"Error cleaning up old attempts: {e}")
        return 0

