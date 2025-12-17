"""Expert service for database operations with PostgreSQL."""
import os
import uuid
from datetime import datetime
from typing import Optional, List
import asyncpg
import logging

logger = logging.getLogger(__name__)

# Database connection pool
_pool: Optional[asyncpg.Pool] = None


def get_db_config():
    """Get database configuration from environment variables."""
    return {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "user": os.getenv("POSTGRES_USER", "launches_user"),
        "password": os.getenv("POSTGRES_PASSWORD", "launches_password"),
        "database": os.getenv("POSTGRES_DB", "launches_db"),
    }


async def get_pool() -> asyncpg.Pool:
    """Get or create database connection pool."""
    global _pool
    if _pool is None:
        config = get_db_config()
        _pool = await asyncpg.create_pool(
            host=config["host"],
            port=config["port"],
            user=config["user"],
            password=config["password"],
            database=config["database"],
            min_size=1,
            max_size=10,
        )
        logger.info(f"PostgreSQL connection pool created: {config['host']}:{config['port']}/{config['database']}")
    return _pool


async def close_pool():
    """Close database connection pool."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
        logger.info("PostgreSQL connection pool closed")


async def init_database():
    """Initialize the database and create tables if they don't exist."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS experts (
                    id VARCHAR(255) PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)
            logger.info("Experts table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        raise


async def create_expert(name: str, description: Optional[str] = None) -> dict:
    """Create a new expert."""
    expert_id = str(uuid.uuid4())
    now = datetime.utcnow()
    
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO experts (id, name, description, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5)
                """,
                expert_id, name, description, now, now
            )
            
            # Fetch the created expert
            row = await conn.fetchrow(
                "SELECT id, name, description, created_at, updated_at FROM experts WHERE id = $1",
                expert_id
            )
            if row:
                return {
                    "id": row["id"],
                    "name": row["name"],
                    "description": row["description"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
        raise Exception("Failed to retrieve created expert")
    except Exception as e:
        logger.error(f"Error creating expert: {e}")
        raise


async def get_expert(expert_id: str) -> Optional[dict]:
    """Get an expert by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, name, description, created_at, updated_at FROM experts WHERE id = $1",
                expert_id
            )
            if row:
                return {
                    "id": row["id"],
                    "name": row["name"],
                    "description": row["description"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting expert: {e}")
        raise


async def list_experts() -> List[dict]:
    """List all experts."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, name, description, created_at, updated_at FROM experts ORDER BY created_at DESC"
            )
            return [
                {
                    "id": row["id"],
                    "name": row["name"],
                    "description": row["description"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing experts: {e}")
        raise


async def update_expert(expert_id: str, name: Optional[str] = None, description: Optional[str] = None) -> Optional[dict]:
    """Update an expert."""
    now = datetime.utcnow()
    
    # Build update query dynamically
    updates = []
    params = []
    param_num = 1
    
    if name is not None:
        updates.append(f"name = ${param_num}")
        params.append(name)
        param_num += 1
    
    if description is not None:
        updates.append(f"description = ${param_num}")
        params.append(description)
        param_num += 1
    
    if not updates:
        # No updates to make, just return the current expert
        return await get_expert(expert_id)
    
    updates.append(f"updated_at = ${param_num}")
    params.append(now)
    param_num += 1
    
    # Add expert_id as last parameter
    params.append(expert_id)
    
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = f"UPDATE experts SET {', '.join(updates)} WHERE id = ${param_num}"
            await conn.execute(query, *params)
            
            # Return updated expert
            return await get_expert(expert_id)
    except Exception as e:
        logger.error(f"Error updating expert: {e}")
        raise


async def delete_expert(expert_id: str) -> bool:
    """Delete an expert."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute("DELETE FROM experts WHERE id = $1", expert_id)
            # result is a string like "DELETE 1", extract the number
            deleted_count = int(result.split()[-1]) if result else 0
            return deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting expert: {e}")
        raise
