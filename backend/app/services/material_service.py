"""Material service for database operations with PostgreSQL."""
import os
import uuid
from datetime import datetime
from typing import Optional, List, Dict
import asyncpg
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Database connection pool (reuse from expert_service)
from backend.app.services.expert_service import get_pool, close_pool

# Materials directory for file storage (relative to project root)
_materials_dir = os.getenv("MATERIALS_DIR", "materials")
MATERIALS_DIR = Path(_materials_dir) if os.path.isabs(_materials_dir) else Path(__file__).parent.parent.parent.parent / _materials_dir


async def init_materials_table():
    """Initialize the materials table if it doesn't exist."""
    try:
        # Ensure materials directory exists
        MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
        
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create table if it doesn't exist
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS materials (
                    id VARCHAR(255) PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    filename VARCHAR(500) NOT NULL,
                    file_path VARCHAR(1000) NOT NULL,
                    file_size BIGINT NOT NULL,
                    mime_type VARCHAR(255),
                    user_id VARCHAR(255) NOT NULL,
                    is_system BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # Add is_system column if it doesn't exist (migration)
            try:
                await conn.execute("""
                    ALTER TABLE materials ADD COLUMN IF NOT EXISTS is_system BOOLEAN DEFAULT FALSE
                """)
            except Exception as e:
                logger.warning(f"Column is_system might already exist: {e}")

            # Add folder_id column if it doesn't exist (migration)
            try:
                await conn.execute("""
                    ALTER TABLE materials ADD COLUMN IF NOT EXISTS folder_id VARCHAR(255)
                """)
            except Exception as e:
                logger.warning(f"Column folder_id might already exist: {e}")

            # Create index on folder_id for faster queries
            try:
                await conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_materials_folder_id ON materials(folder_id)
                """)
            except Exception as e:
                logger.warning(f"Index idx_materials_folder_id might already exist: {e}")

            # Update existing records to set is_system = FALSE where it's NULL
            try:
                await conn.execute("""
                    UPDATE materials SET is_system = FALSE WHERE is_system IS NULL
                """)
                logger.info("Updated existing materials to set is_system = FALSE")
            except Exception as e:
                logger.warning(f"Error updating existing materials: {e}")

            # Create index on user_id for faster queries
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_materials_user_id ON materials(user_id)
            """)

            logger.info("Materials table initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing materials table: {e}")
        raise


async def create_material(
    name: str,
    filename: str,
    file_path: str,
    file_size: int,
    user_id: str,
    mime_type: Optional[str] = None,
    is_system: bool = False,
    material_id: Optional[str] = None,
    group_id: Optional[str] = None
) -> dict:
    """Create a new material record.

    Args:
        material_id: Optional ID for the material. If not provided, generates new UUID.
                     IMPORTANT: Pass this when file was already saved with specific ID.
        group_id: Optional group ID for group-scoped system materials.
    """
    if material_id is None:
        material_id = str(uuid.uuid4())
    now = datetime.utcnow()

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO materials (id, name, filename, file_path, file_size, mime_type, user_id, is_system, group_id, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                """,
                material_id, name, filename, file_path, file_size, mime_type, user_id, is_system, group_id, now, now
            )

            # Fetch the created material
            row = await conn.fetchrow(
                "SELECT id, name, filename, file_path, file_size, mime_type, user_id, is_system, folder_id, group_id, created_at, updated_at FROM materials WHERE id = $1",
                material_id
            )
            if row:
                return {
                    "id": row["id"],
                    "name": row["name"],
                    "filename": row["filename"],
                    "file_path": row["file_path"],
                    "file_size": row["file_size"],
                    "mime_type": row["mime_type"],
                    "user_id": row["user_id"],
                    "is_system": row["is_system"],
                    "group_id": row.get("group_id"),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
        raise Exception("Failed to retrieve created material")
    except Exception as e:
        logger.error(f"Error creating material: {e}")
        raise


async def get_material(material_id: str, user_id: str) -> Optional[dict]:
    """Get a material by ID for a specific user (includes system materials)."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, name, filename, file_path, file_size, mime_type, user_id, is_system, folder_id, created_at, updated_at FROM materials WHERE id = $1 AND (user_id = $2 OR is_system = true)",
                material_id, user_id
            )
            if row:
                return {
                    "id": row["id"],
                    "name": row["name"],
                    "filename": row["filename"],
                    "file_path": row["file_path"],
                    "file_size": row["file_size"],
                    "mime_type": row["mime_type"],
                    "user_id": row["user_id"],
                    "is_system": row["is_system"],
                    "folder_id": row.get("folder_id"),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
    except Exception as e:
        logger.error(f"Error getting material: {e}")
        raise


async def list_materials(user_id: str, group_id: Optional[str] = None) -> List[dict]:
    """List all materials for a specific user (includes both user materials and system materials).
    System materials are filtered by group_id: user sees group-specific + global (NULL) system materials.
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if group_id:
                rows = await conn.fetch(
                    """SELECT id, name, filename, file_path, file_size, mime_type, user_id, is_system, folder_id, created_at, updated_at
                    FROM materials
                    WHERE user_id = $1
                       OR (is_system = true AND (group_id IS NULL OR group_id = $2))
                    ORDER BY created_at DESC""",
                    user_id, group_id
                )
            else:
                rows = await conn.fetch(
                    """SELECT id, name, filename, file_path, file_size, mime_type, user_id, is_system, folder_id, created_at, updated_at
                    FROM materials
                    WHERE user_id = $1
                       OR (is_system = true AND group_id IS NULL)
                    ORDER BY created_at DESC""",
                    user_id
                )
            return [
                {
                    "id": row["id"],
                    "name": row["name"],
                    "filename": row["filename"],
                    "file_path": row["file_path"],
                    "file_size": row["file_size"],
                    "mime_type": row["mime_type"],
                    "user_id": row["user_id"],
                    "is_system": row["is_system"],
                    "folder_id": row.get("folder_id"),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing materials: {e}")
        raise


async def delete_material(material_id: str, user_id: str) -> bool:
    """Delete a material and its file. Users can only delete their own materials, not system materials."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Get material info before deleting
            row = await conn.fetchrow(
                "SELECT file_path, is_system FROM materials WHERE id = $1 AND user_id = $2",
                material_id, user_id
            )

            if not row:
                return False

            # Prevent deletion of system materials by regular users
            if row["is_system"]:
                logger.warning(f"User {user_id} attempted to delete system material {material_id}")
                return False

            file_path = row["file_path"]

            # Delete from database
            result = await conn.execute(
                "DELETE FROM materials WHERE id = $1 AND user_id = $2 AND is_system = false",
                material_id, user_id
            )

            # Delete file from filesystem
            if result == "DELETE 1":
                try:
                    full_path = MATERIALS_DIR / file_path
                    if full_path.exists():
                        full_path.unlink()
                        logger.info(f"Deleted material file: {full_path}")
                except Exception as e:
                    logger.warning(f"Failed to delete material file {file_path}: {e}")

                return True

            return False
    except Exception as e:
        logger.error(f"Error deleting material: {e}")
        raise


def get_material_file_path(material_id: str, filename: str, user_id: str) -> Path:
    """Get the file path for storing a material file."""
    # Store files in user-specific directories: materials/{user_id}/{material_id}_{filename}
    user_dir = MATERIALS_DIR / user_id
    user_dir.mkdir(parents=True, exist_ok=True)

    # Sanitize filename to avoid path traversal
    safe_filename = "".join(c for c in filename if c.isalnum() or c in ".-_ ")
    safe_filename = safe_filename.strip()

    file_path = user_dir / f"{material_id}_{safe_filename}"
    return file_path


async def delete_system_material(material_id: str) -> bool:
    """Delete a system material (admin only). Deletes both database record and file."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Get material info before deleting
            row = await conn.fetchrow(
                "SELECT file_path, is_system FROM materials WHERE id = $1 AND is_system = true",
                material_id
            )

            if not row:
                logger.warning(f"System material {material_id} not found")
                return False

            file_path = row["file_path"]

            # Delete from database
            result = await conn.execute(
                "DELETE FROM materials WHERE id = $1 AND is_system = true",
                material_id
            )

            # Delete file from filesystem
            if result == "DELETE 1":
                try:
                    full_path = MATERIALS_DIR / file_path
                    if full_path.exists():
                        full_path.unlink()
                        logger.info(f"Deleted system material file: {full_path}")
                except Exception as e:
                    logger.warning(f"Failed to delete system material file {file_path}: {e}")

                return True

            return False
    except Exception as e:
        logger.error(f"Error deleting system material: {e}")
        raise


async def list_system_materials(group_id: Optional[str] = None) -> List[dict]:
    """List system materials. If group_id is provided, returns group-specific + global materials."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            if group_id:
                rows = await conn.fetch(
                    """SELECT id, name, filename, file_path, file_size, mime_type, user_id, is_system, folder_id, created_at, updated_at
                    FROM materials WHERE is_system = true AND (group_id IS NULL OR group_id = $1)
                    ORDER BY created_at DESC""",
                    group_id
                )
            else:
                rows = await conn.fetch(
                    "SELECT id, name, filename, file_path, file_size, mime_type, user_id, is_system, folder_id, created_at, updated_at FROM materials WHERE is_system = true ORDER BY created_at DESC"
                )
            return [
                {
                    "id": row["id"],
                    "name": row["name"],
                    "filename": row["filename"],
                    "file_path": row["file_path"],
                    "file_size": row["file_size"],
                    "mime_type": row["mime_type"],
                    "user_id": row["user_id"],
                    "is_system": row["is_system"],
                    "folder_id": row.get("folder_id"),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error listing system materials: {e}")
        raise

