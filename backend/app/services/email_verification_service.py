"""Email verification service for managing verification codes."""
import uuid
import random
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
import logging

logger = logging.getLogger(__name__)

# Reuse the same pool from expert_service
from backend.app.services.expert_service import get_pool
from backend.app.services.user_service import get_user_by_id

# Verification configuration
CODE_EXPIRATION_MINUTES = 10
MAX_ATTEMPTS = 5
BLOCK_DURATION_MINUTES = 10
RESEND_DELAY_SECONDS = 60


async def init_email_verification_table():
    """Initialize the email_verification_codes table if it doesn't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS email_verification_codes (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    email VARCHAR(255) NOT NULL,
                    code VARCHAR(6) NOT NULL,
                    expires_at TIMESTAMP NOT NULL,
                    attempts_left INTEGER NOT NULL DEFAULT 5,
                    blocked_until TIMESTAMP NULL,
                    created_at TIMESTAMP NOT NULL,
                    last_resend_at TIMESTAMP NULL
                )
            """)

            # Create indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_verification_user_id 
                ON email_verification_codes(user_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_verification_email 
                ON email_verification_codes(email)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_verification_expires 
                ON email_verification_codes(expires_at)
            """)

            logger.info("Email verification codes table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing email_verification_codes table: {e}")
        raise


def generate_verification_code() -> str:
    """Generate a random 6-digit verification code."""
    return str(random.randint(100000, 999999))


async def create_verification_request(user_id: str, email: str) -> str:
    """
    Create a new verification code for the user.
    Deletes any existing codes for this user first.

    Args:
        user_id: User ID
        email: User email

    Returns:
        The generated verification code
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()
            expires_at = now + timedelta(minutes=CODE_EXPIRATION_MINUTES)
            code = generate_verification_code()
            record_id = str(uuid.uuid4())

            # Delete any existing verification codes for this user
            await conn.execute("""
                DELETE FROM email_verification_codes WHERE user_id = $1
            """, user_id)

            # Create new verification code
            await conn.execute("""
                INSERT INTO email_verification_codes 
                (id, user_id, email, code, expires_at, attempts_left, created_at, last_resend_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """, record_id, user_id, email, code, expires_at, MAX_ATTEMPTS, now, now)

            logger.info(f"Created verification code for user_id={user_id}, expires_at={expires_at}")
            return code

    except Exception as e:
        logger.error(f"Error creating verification request: {e}")
        raise


async def verify_code(user_id: str, code: str) -> Tuple[bool, Optional[str], Optional[int]]:
    """
    Verify the code for a user.

    Args:
        user_id: User ID
        code: Verification code

    Returns:
        Tuple of (success, error_message, attempts_left)
        - success: True if code is correct and user is verified
        - error_message: Error message if verification failed
        - attempts_left: Number of attempts remaining (None if verified or blocked)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()

            # Get the verification record
            row = await conn.fetchrow("""
                SELECT id, code, expires_at, attempts_left, blocked_until
                FROM email_verification_codes
                WHERE user_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, user_id)

            if not row:
                return False, "No verification code found. Please register again.", None

            # Check if blocked
            if row['blocked_until'] and row['blocked_until'] > now:
                remaining_seconds = int((row['blocked_until'] - now).total_seconds())
                remaining_minutes = max(1, remaining_seconds // 60)
                return False, f"Too many failed attempts. Please try again in {remaining_minutes} minute(s).", None

            # Check if expired
            if row['expires_at'] < now:
                return False, "Verification code has expired. Please request a new one.", None

            # Check if no attempts left
            if row['attempts_left'] <= 0:
                # Block for BLOCK_DURATION_MINUTES
                blocked_until = now + timedelta(minutes=BLOCK_DURATION_MINUTES)
                await conn.execute("""
                    UPDATE email_verification_codes
                    SET blocked_until = $1
                    WHERE id = $2
                """, blocked_until, row['id'])
                return False, f"Too many failed attempts. Please try again in {BLOCK_DURATION_MINUTES} minutes.", None

            # Check if code matches
            if row['code'] != code:
                # Decrease attempts
                new_attempts = row['attempts_left'] - 1
                await conn.execute("""
                    UPDATE email_verification_codes
                    SET attempts_left = $1
                    WHERE id = $2
                """, new_attempts, row['id'])

                logger.warning(f"Invalid verification code for user_id={user_id}. Attempts left: {new_attempts}")

                if new_attempts <= 0:
                    # Block user
                    blocked_until = now + timedelta(minutes=BLOCK_DURATION_MINUTES)
                    await conn.execute("""
                        UPDATE email_verification_codes
                        SET blocked_until = $1
                        WHERE id = $2
                    """, blocked_until, row['id'])
                    return False, f"Invalid code. Too many attempts. Blocked for {BLOCK_DURATION_MINUTES} minutes.", None

                return False, f"Invalid verification code. {new_attempts} attempt(s) remaining.", new_attempts

            # Code is correct - activate user
            await conn.execute("""
                UPDATE users
                SET is_verified = TRUE, is_active = TRUE
                WHERE id = $1
            """, user_id)

            # Delete the verification code
            await conn.execute("""
                DELETE FROM email_verification_codes WHERE id = $1
            """, row['id'])

            logger.info(f"User verified successfully: user_id={user_id}")
            return True, None, None

    except Exception as e:
        logger.error(f"Error verifying code: {e}")
        raise


async def resend_code(user_id: str, email: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Resend verification code to user.

    Args:
        user_id: User ID
        email: User email

    Returns:
        Tuple of (success, error_message, new_code)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()

            # Get the verification record
            row = await conn.fetchrow("""
                SELECT id, last_resend_at, blocked_until
                FROM email_verification_codes
                WHERE user_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, user_id)

            if not row:
                # No existing code, create new one
                code = await create_verification_request(user_id, email)
                return True, None, code

            # Check if blocked
            if row['blocked_until'] and row['blocked_until'] > now:
                remaining_seconds = int((row['blocked_until'] - now).total_seconds())
                remaining_minutes = max(1, remaining_seconds // 60)
                return False, f"Account is temporarily blocked. Try again in {remaining_minutes} minute(s).", None

            # Check resend delay
            if row['last_resend_at']:
                time_since_last = (now - row['last_resend_at']).total_seconds()
                if time_since_last < RESEND_DELAY_SECONDS:
                    remaining = int(RESEND_DELAY_SECONDS - time_since_last)
                    return False, f"Please wait {remaining} seconds before requesting a new code.", None

            # Create new code
            code = await create_verification_request(user_id, email)
            return True, None, code

    except Exception as e:
        logger.error(f"Error resending code: {e}")
        raise


async def check_resend_availability(user_id: str) -> Tuple[bool, Optional[int]]:
    """
    Check if user can request a code resend.

    Args:
        user_id: User ID

    Returns:
        Tuple of (can_resend, seconds_until_available)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()

            row = await conn.fetchrow("""
                SELECT last_resend_at, blocked_until
                FROM email_verification_codes
                WHERE user_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, user_id)

            if not row:
                return True, None

            # Check if blocked
            if row['blocked_until'] and row['blocked_until'] > now:
                return False, None

            # Check resend delay
            if row['last_resend_at']:
                time_since_last = (now - row['last_resend_at']).total_seconds()
                if time_since_last < RESEND_DELAY_SECONDS:
                    remaining = int(RESEND_DELAY_SECONDS - time_since_last)
                    return False, remaining

            return True, None

    except Exception as e:
        logger.error(f"Error checking resend availability: {e}")
        return False, None


async def get_verification_status(user_id: str) -> dict:
    """
    Get verification status for a user.

    Args:
        user_id: User ID

    Returns:
        Dictionary with verification status
    """
    try:
        # Get user info
        user = await get_user_by_id(user_id)
        if not user:
            return {
                "is_verified": False,
                "attempts_left": None,
                "expires_at": None,
                "can_resend": False,
                "blocked_until": None
            }

        if user['is_verified']:
            return {
                "is_verified": True,
                "attempts_left": None,
                "expires_at": None,
                "can_resend": False,
                "blocked_until": None
            }

        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()

            row = await conn.fetchrow("""
                SELECT expires_at, attempts_left, blocked_until, last_resend_at
                FROM email_verification_codes
                WHERE user_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, user_id)

            if not row:
                return {
                    "is_verified": False,
                    "attempts_left": None,
                    "expires_at": None,
                    "can_resend": True,
                    "blocked_until": None
                }

            # Check resend availability
            can_resend = True
            if row['blocked_until'] and row['blocked_until'] > now:
                can_resend = False
            elif row['last_resend_at']:
                time_since_last = (now - row['last_resend_at']).total_seconds()
                if time_since_last < RESEND_DELAY_SECONDS:
                    can_resend = False

            expires_at = row['expires_at']
            blocked_until = row['blocked_until']
            if expires_at and expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if blocked_until and blocked_until.tzinfo is None:
                blocked_until = blocked_until.replace(tzinfo=timezone.utc)

            return {
                "is_verified": False,
                "attempts_left": row['attempts_left'] if row['expires_at'] > now else None,
                "expires_at": expires_at,
                "can_resend": can_resend,
                "blocked_until": blocked_until if blocked_until and blocked_until > now else None
            }

    except Exception as e:
        logger.error(f"Error getting verification status: {e}")
        raise


async def cleanup_expired_codes(hours: int = 24) -> int:
    """
    Clean up expired verification codes (optional maintenance function).

    Args:
        hours: Delete codes older than this many hours

    Returns:
        Number of records deleted
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            cutoff = datetime.utcnow() - timedelta(hours=hours)

            result = await conn.execute("""
                DELETE FROM email_verification_codes
                WHERE created_at < $1
            """, cutoff)

            deleted_count = int(result.split()[-1]) if result else 0
            logger.info(f"Cleaned up {deleted_count} expired verification codes")
            return deleted_count

    except Exception as e:
        logger.error(f"Error cleaning up expired codes: {e}")
        return 0

