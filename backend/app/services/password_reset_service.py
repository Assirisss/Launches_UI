"""Password reset service for managing reset codes."""
import uuid
import random
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
import logging

logger = logging.getLogger(__name__)

# Reuse the same pool from expert_service
from backend.app.services.expert_service import get_pool
from backend.app.services.user_service import get_user_by_id, update_user_password

# Reset configuration
CODE_EXPIRATION_MINUTES = 15
MAX_ATTEMPTS = 5
BLOCK_DURATION_MINUTES = 30
RESEND_DELAY_SECONDS = 60


async def init_password_reset_table():
    """Initialize the password_reset_codes table if it doesn't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS password_reset_codes (
                    id VARCHAR(255) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    email VARCHAR(255) NOT NULL,
                    code VARCHAR(6) NOT NULL,
                    expires_at TIMESTAMP NOT NULL,
                    attempts_left INTEGER NOT NULL DEFAULT 5,
                    blocked_until TIMESTAMP NULL,
                    created_at TIMESTAMP NOT NULL,
                    last_resend_at TIMESTAMP NULL,
                    is_used BOOLEAN DEFAULT FALSE
                )
            """)

            # Create indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_password_reset_user_id
                ON password_reset_codes(user_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_password_reset_email
                ON password_reset_codes(email)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_password_reset_expires
                ON password_reset_codes(expires_at)
            """)

            logger.info("Password reset codes table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing password_reset_codes table: {e}")
        raise


def generate_reset_code() -> str:
    """Generate a random 6-digit reset code."""
    return str(random.randint(100000, 999999))


async def create_password_reset_request(user_id: str, email: str) -> str:
    """
    Create a new password reset code for the user.
    Deletes any existing codes for this user first.

    Args:
        user_id: User ID
        email: User email

    Returns:
        The generated reset code
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()
            expires_at = now + timedelta(minutes=CODE_EXPIRATION_MINUTES)
            code = generate_reset_code()
            record_id = str(uuid.uuid4())

            # Delete any existing reset codes for this user
            await conn.execute("""
                DELETE FROM password_reset_codes WHERE user_id = $1
            """, user_id)

            # Create new reset code
            await conn.execute("""
                INSERT INTO password_reset_codes
                (id, user_id, email, code, expires_at, attempts_left, created_at, last_resend_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """, record_id, user_id, email, code, expires_at, MAX_ATTEMPTS, now, now)

            logger.info(f"Created password reset code for user_id={user_id}, expires_at={expires_at}")
            return code

    except Exception as e:
        logger.error(f"Error creating password reset request: {e}")
        raise


async def verify_reset_code(user_id: str, code: str) -> Tuple[bool, Optional[str], Optional[int]]:
    """
    Verify the reset code for a user (without resetting password).

    Args:
        user_id: User ID
        code: Reset code

    Returns:
        Tuple of (success, error_message, attempts_left)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()

            # Get the reset record
            row = await conn.fetchrow("""
                SELECT id, code, expires_at, attempts_left, blocked_until, is_used
                FROM password_reset_codes
                WHERE user_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, user_id)

            if not row:
                return False, "No reset code found. Please request a new one.", None

            # Check if already used
            if row['is_used']:
                return False, "This reset code has already been used. Please request a new one.", None

            # Check if blocked
            if row['blocked_until'] and row['blocked_until'] > now:
                remaining_seconds = int((row['blocked_until'] - now).total_seconds())
                remaining_minutes = max(1, remaining_seconds // 60)
                return False, f"Too many failed attempts. Please try again in {remaining_minutes} minute(s).", None

            # Check if expired
            if row['expires_at'] < now:
                return False, "Reset code has expired. Please request a new one.", None

            # Check if no attempts left
            if row['attempts_left'] <= 0:
                blocked_until = now + timedelta(minutes=BLOCK_DURATION_MINUTES)
                await conn.execute("""
                    UPDATE password_reset_codes
                    SET blocked_until = $1
                    WHERE id = $2
                """, blocked_until, row['id'])
                return False, f"Too many failed attempts. Blocked for {BLOCK_DURATION_MINUTES} minutes.", None

            # Check if code matches
            if row['code'] != code:
                new_attempts = row['attempts_left'] - 1
                await conn.execute("""
                    UPDATE password_reset_codes
                    SET attempts_left = $1
                    WHERE id = $2
                """, new_attempts, row['id'])

                logger.warning(f"Invalid reset code for user_id={user_id}. Attempts left: {new_attempts}")

                if new_attempts <= 0:
                    blocked_until = now + timedelta(minutes=BLOCK_DURATION_MINUTES)
                    await conn.execute("""
                        UPDATE password_reset_codes
                        SET blocked_until = $1
                        WHERE id = $2
                    """, blocked_until, row['id'])
                    return False, f"Invalid code. Too many attempts. Blocked for {BLOCK_DURATION_MINUTES} minutes.", None

                return False, f"Invalid reset code. {new_attempts} attempt(s) remaining.", new_attempts

            # Code is correct
            logger.info(f"Reset code verified successfully for user_id={user_id}")
            return True, None, None

    except Exception as e:
        logger.error(f"Error verifying reset code: {e}")
        raise


async def reset_password_with_code(user_id: str, code: str, new_password: str) -> Tuple[bool, Optional[str]]:
    """
    Reset user password with verified code.

    Args:
        user_id: User ID
        code: Reset code
        new_password: New password

    Returns:
        Tuple of (success, error_message)
    """
    try:
        # First verify the code
        success, error, _ = await verify_reset_code(user_id, code)
        if not success:
            return False, error

        # Update password
        await update_user_password(user_id, new_password)

        # Mark code as used and delete
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                DELETE FROM password_reset_codes WHERE user_id = $1
            """, user_id)

        logger.info(f"Password reset successful for user_id={user_id}")
        return True, None

    except Exception as e:
        logger.error(f"Error resetting password: {e}")
        raise


async def resend_reset_code(user_id: str, email: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Resend reset code to user.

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

            # Get the reset record
            row = await conn.fetchrow("""
                SELECT id, last_resend_at, blocked_until
                FROM password_reset_codes
                WHERE user_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, user_id)

            if not row:
                # No existing code, create new one
                code = await create_password_reset_request(user_id, email)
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
            code = await create_password_reset_request(user_id, email)
            return True, None, code

    except Exception as e:
        logger.error(f"Error resending reset code: {e}")
        raise


async def get_reset_status(user_id: str) -> dict:
    """
    Get password reset status for a user.

    Args:
        user_id: User ID

    Returns:
        Dictionary with reset status
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            now = datetime.utcnow()

            row = await conn.fetchrow("""
                SELECT expires_at, attempts_left, blocked_until, last_resend_at
                FROM password_reset_codes
                WHERE user_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, user_id)

            if not row:
                return {
                    "has_code": False,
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
                "has_code": True,
                "attempts_left": row['attempts_left'] if row['expires_at'] > now else None,
                "expires_at": expires_at,
                "can_resend": can_resend,
                "blocked_until": blocked_until if blocked_until and blocked_until > now else None
            }

    except Exception as e:
        logger.error(f"Error getting reset status: {e}")
        raise
