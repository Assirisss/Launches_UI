"""User service for database operations with PostgreSQL."""
import os
import uuid
from datetime import datetime
from typing import Optional, List
import asyncpg
import logging

from backend.app.core.security import get_password_hash, verify_password
from backend.app.models.user import UserRole

logger = logging.getLogger(__name__)

# Reuse the same pool from expert_service
from backend.app.services.expert_service import get_pool


async def init_users_table():
    """Initialize the users table if it doesn't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id VARCHAR(255) PRIMARY KEY,
                    username VARCHAR(100) UNIQUE NOT NULL,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    hashed_password VARCHAR(255) NOT NULL,
                    role VARCHAR(50) NOT NULL DEFAULT 'user',
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)
            
            # Add is_verified column if it doesn't exist (for existing databases)
            try:
                await conn.execute("""
                    ALTER TABLE users ADD COLUMN IF NOT EXISTS is_verified BOOLEAN NOT NULL DEFAULT FALSE
                """)
            except Exception as e:
                logger.debug(f"Column is_verified may already exist: {e}")

            # Add terms_accepted_at column if it doesn't exist
            try:
                await conn.execute("""
                    ALTER TABLE users ADD COLUMN IF NOT EXISTS terms_accepted_at TIMESTAMP
                """)
            except Exception as e:
                logger.debug(f"Column terms_accepted_at may already exist: {e}")

            # Create indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)
            """)

            logger.info("Users table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing users table: {e}")
        raise


async def create_user(
    username: str,
    email: str,
    password: str,
    role: UserRole = UserRole.USER,
    is_verified: bool = False,
    is_active: bool = True,
    terms_accepted_at: Optional[datetime] = None
) -> dict:
    """
    Create a new user.

    Args:
        username: Unique username
        email: Unique email
        password: Plain password (will be hashed)
        role: User role (default: user)

    Returns:
        Created user dictionary
    """
    user_id = str(uuid.uuid4())
    now = datetime.utcnow()
    normalized_email = email.strip().lower()
    hashed_password = get_password_hash(password)

    # Convert role enum to string value
    role_value = role.value if hasattr(role, 'value') else str(role)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO users (id, username, email, hashed_password, role, is_active, is_verified, terms_accepted_at, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                """,
                user_id, username, normalized_email, hashed_password, role_value, is_active, is_verified, terms_accepted_at, now, now
            )

            # Fetch the created user
            row = await conn.fetchrow(
                "SELECT id, username, email, hashed_password, role, is_active, is_verified, group_id, created_at, updated_at FROM users WHERE id = $1",
                user_id
            )
            if row:
                return {
                    "id": row["id"],
                    "username": row["username"],
                    "email": row["email"],
                    "hashed_password": row["hashed_password"],
                    "role": row["role"],
                    "is_active": row["is_active"],
                    "is_verified": row["is_verified"],
                    "group_id": row["group_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
        raise Exception("Failed to retrieve created user")
    except asyncpg.UniqueViolationError as e:
        logger.error(f"User already exists: {e}")
        raise ValueError("Username or email already exists")
    except Exception as e:
        logger.error(f"Error creating user: {e}")
        raise


async def get_user_by_username(username: str) -> Optional[dict]:
    """Get a user by username."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, username, email, hashed_password, role, is_active, is_verified, group_id, created_at, updated_at FROM users WHERE username = $1",
                username
            )
            if row:
                return {
                    "id": row["id"],
                    "username": row["username"],
                    "email": row["email"],
                    "hashed_password": row["hashed_password"],
                    "role": row["role"],
                    "is_active": row["is_active"],
                    "is_verified": row["is_verified"],
                    "group_id": row["group_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting user by username: {e}")
        raise


async def get_user_by_id(user_id: str) -> Optional[dict]:
    """Get a user by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, username, email, hashed_password, role, is_active, is_verified, group_id, created_at, updated_at FROM users WHERE id = $1",
                user_id
            )
            if row:
                return {
                    "id": row["id"],
                    "username": row["username"],
                    "email": row["email"],
                    "hashed_password": row["hashed_password"],
                    "role": row["role"],
                    "is_active": row["is_active"],
                    "is_verified": row["is_verified"],
                    "group_id": row["group_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting user by id: {e}")
        raise


async def get_user_by_email(email: str) -> Optional[dict]:
    """Get a user by email."""
    try:
        normalized_email = email.strip().lower()
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, username, email, hashed_password, role, is_active, is_verified, group_id, created_at, updated_at FROM users WHERE LOWER(email) = $1",
                normalized_email
            )
            if row:
                return {
                    "id": row["id"],
                    "username": row["username"],
                    "email": row["email"],
                    "hashed_password": row["hashed_password"],
                    "role": row["role"],
                    "is_active": row["is_active"],
                    "is_verified": row["is_verified"],
                    "group_id": row["group_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting user by email: {e}")
        raise


async def list_users(group_id: Optional[str] = None) -> List[dict]:
    """List all users (without passwords). Optionally filter by group_id."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if group_id:
                rows = await conn.fetch(
                    "SELECT id, username, email, role, is_active, is_verified, group_id, created_at, updated_at FROM users WHERE group_id = $1 ORDER BY created_at DESC",
                    group_id
                )
            else:
                rows = await conn.fetch(
                    "SELECT id, username, email, role, is_active, is_verified, group_id, created_at, updated_at FROM users ORDER BY created_at DESC"
                )
            return [
                {
                    "id": row["id"],
                    "username": row["username"],
                    "email": row["email"],
                    "role": row["role"],
                    "is_active": row["is_active"],
                    "is_verified": row["is_verified"],
                    "group_id": row["group_id"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing users: {e}")
        raise


async def authenticate_user(email: str, password: str) -> Optional[dict]:
    """
    Authenticate user by email and password.

    Args:
        email: User email address
        password: Plain password

    Returns:
        User dict if authenticated, None otherwise
    """
    user = await get_user_by_email(email)
    if not user:
        return None

    if not verify_password(password, user["hashed_password"]):
        return None

    if not user["is_active"]:
        return None

    return user


async def count_users() -> int:
    """Count total number of users."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            count = await conn.fetchval("SELECT COUNT(*) FROM users")
            return count if count else 0
    except Exception as e:
        logger.error(f"Error counting users: {e}")
        raise


async def update_user(
    user_id: str,
    email: Optional[str] = None,
    password: Optional[str] = None
) -> Optional[dict]:
    """Update a user."""
    now = datetime.utcnow()

    updates = []
    params = []
    param_num = 1

    if email is not None:
        updates.append(f"email = ${param_num}")
        params.append(email)
        param_num += 1

    if password is not None:
        hashed_password = get_password_hash(password)
        updates.append(f"hashed_password = ${param_num}")
        params.append(hashed_password)
        param_num += 1

    if not updates:
        return await get_user_by_id(user_id)

    updates.append(f"updated_at = ${param_num}")
    params.append(now)
    param_num += 1

    params.append(user_id)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = f"UPDATE users SET {', '.join(updates)} WHERE id = ${param_num}"
            await conn.execute(query, *params)

            return await get_user_by_id(user_id)
    except Exception as e:
        logger.error(f"Error updating user: {e}")
        raise


async def update_user_role(
    user_id: str,
    new_role: UserRole
) -> Optional[dict]:
    """Update user role (super admin only operation)."""
    from datetime import datetime

    now = datetime.utcnow()
    role_value = new_role.value if hasattr(new_role, 'value') else str(new_role)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Проверить существование пользователя
            existing = await conn.fetchrow(
                "SELECT id FROM users WHERE id = $1", user_id
            )
            if not existing:
                return None

            # Обновить роль
            await conn.execute(
                "UPDATE users SET role = $1, updated_at = $2 WHERE id = $3",
                role_value, now, user_id
            )

            # Вернуть обновленного пользователя
            return await get_user_by_id(user_id)
    except Exception as e:
        logger.error(f"Error updating user role: {e}")
        raise


async def update_user_password(user_id: str, new_password: str) -> Optional[dict]:
    """
    Update user password (for password reset).

    Args:
        user_id: User ID
        new_password: New plain password (will be hashed)

    Returns:
        Updated user dict
    """
    return await update_user(user_id, password=new_password)
