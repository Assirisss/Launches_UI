"""Folder service for managing expert folders in PostgreSQL."""
import uuid
from datetime import datetime
from typing import Optional, List, Dict
import logging

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)


async def create_folder(name: str, user_id: str, color: Optional[str] = None) -> Dict:
    """
    Create a new folder.

    Args:
        name: Folder name
        user_id: User ID who owns the folder
        color: Optional folder color for UI

    Returns:
        Created folder data
    """
    pool = await get_pool()
    folder_id = str(uuid.uuid4())
    now = datetime.utcnow()

    # Get max position for this user's folders
    async with pool.acquire() as conn:
        max_position = await conn.fetchval(
            "SELECT COALESCE(MAX(position), -1) FROM folders WHERE user_id = $1",
            user_id
        )
        position = max_position + 1

        await conn.execute(
            """
            INSERT INTO folders (id, name, user_id, color, position, created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            folder_id, name, user_id, color, position, now, now
        )

        logger.info(f"Created folder {folder_id} for user {user_id}: {name}")

        return {
            "id": folder_id,
            "name": name,
            "user_id": user_id,
            "color": color,
            "position": position,
            "expert_count": 0,
            "created_at": now.isoformat(),
            "updated_at": now.isoformat()
        }


async def get_folders(user_id: str) -> List[Dict]:
    """
    Get all folders for a user.

    Args:
        user_id: User ID

    Returns:
        List of folder data with expert counts
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT
                f.id,
                f.name,
                f.user_id,
                f.color,
                f.position,
                f.created_at,
                f.updated_at,
                COUNT(e.id) as expert_count
            FROM folders f
            LEFT JOIN experts e ON e.folder_id = f.id AND e.user_id = f.user_id
            WHERE f.user_id = $1
            GROUP BY f.id, f.name, f.user_id, f.color, f.position, f.created_at, f.updated_at
            ORDER BY f.position ASC, f.created_at DESC
            """,
            user_id
        )

        folders = []
        for row in rows:
            folders.append({
                "id": row["id"],
                "name": row["name"],
                "user_id": row["user_id"],
                "color": row["color"],
                "position": row["position"],
                "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
                "expert_count": row["expert_count"]
            })

        return folders


async def get_folder(folder_id: str, user_id: str) -> Optional[Dict]:
    """
    Get a specific folder.

    Args:
        folder_id: Folder ID
        user_id: User ID

    Returns:
        Folder data or None if not found
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT
                f.id,
                f.name,
                f.user_id,
                f.color,
                f.position,
                f.created_at,
                f.updated_at,
                COUNT(e.id) as expert_count
            FROM folders f
            LEFT JOIN experts e ON e.folder_id = f.id AND e.user_id = f.user_id
            WHERE f.id = $1 AND f.user_id = $2
            GROUP BY f.id, f.name, f.user_id, f.color, f.position, f.created_at, f.updated_at
            """,
            folder_id, user_id
        )

        if not row:
            return None

        return {
            "id": row["id"],
            "name": row["name"],
            "user_id": row["user_id"],
            "color": row["color"],
            "position": row["position"],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
            "expert_count": row["expert_count"]
        }


async def update_folder(
    folder_id: str,
    user_id: str,
    name: Optional[str] = None,
    color: Optional[str] = None,
    position: Optional[int] = None
) -> Optional[Dict]:
    """
    Update a folder.

    Args:
        folder_id: Folder ID
        user_id: User ID
        name: New folder name (optional)
        color: New folder color (optional)
        position: New position (optional)

    Returns:
        Updated folder data or None if not found
    """
    pool = await get_pool()
    now = datetime.utcnow()

    async with pool.acquire() as conn:
        # Check if folder exists and belongs to user
        existing = await conn.fetchrow(
            "SELECT id FROM folders WHERE id = $1 AND user_id = $2",
            folder_id, user_id
        )

        if not existing:
            return None

        # Build update query dynamically
        updates = []
        params = []
        param_count = 1

        if name is not None:
            updates.append(f"name = ${param_count}")
            params.append(name)
            param_count += 1

        if color is not None:
            updates.append(f"color = ${param_count}")
            params.append(color)
            param_count += 1

        if position is not None:
            updates.append(f"position = ${param_count}")
            params.append(position)
            param_count += 1

        updates.append(f"updated_at = ${param_count}")
        params.append(now)
        param_count += 1

        # Add folder_id and user_id to params
        params.extend([folder_id, user_id])

        query = f"""
            UPDATE folders
            SET {', '.join(updates)}
            WHERE id = ${param_count} AND user_id = ${param_count + 1}
        """

        await conn.execute(query, *params)
        logger.info(f"Updated folder {folder_id}")

        # Return updated folder
        return await get_folder(folder_id, user_id)


async def delete_folder(folder_id: str, user_id: str) -> bool:
    """
    Delete a folder (experts in it will have folder_id set to NULL).

    Args:
        folder_id: Folder ID
        user_id: User ID

    Returns:
        True if deleted, False if not found
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        # First, remove folder reference from experts
        await conn.execute(
            "UPDATE experts SET folder_id = NULL WHERE folder_id = $1 AND user_id = $2",
            folder_id, user_id
        )

        # Delete folder
        result = await conn.execute(
            "DELETE FROM folders WHERE id = $1 AND user_id = $2",
            folder_id, user_id
        )

        # Check if any rows were deleted
        deleted = result.split()[-1] != "0"

        if deleted:
            logger.info(f"Deleted folder {folder_id}")

        return deleted


async def move_expert_to_folder(
    expert_id: str,
    user_id: str,
    folder_id: Optional[str] = None
) -> bool:
    """
    Move expert to a folder or remove from folder (if folder_id is None).

    Args:
        expert_id: Expert ID
        user_id: User ID
        folder_id: Folder ID or None to remove from folder

    Returns:
        True if updated, False if expert/folder not found
    """
    logger.info(f"move_expert_to_folder called: expert_id={expert_id}, user_id={user_id}, folder_id={folder_id}")
    pool = await get_pool()
    now = datetime.utcnow()

    async with pool.acquire() as conn:
        # Check if expert exists and belongs to user
        expert = await conn.fetchrow(
            "SELECT id FROM experts WHERE id = $1 AND user_id = $2",
            expert_id, user_id
        )

        if not expert:
            logger.warning(f"Expert {expert_id} not found for user {user_id}")
            return False

        logger.info(f"Expert found: {expert}")

        # If folder_id is provided, check if it exists and belongs to user
        if folder_id is not None:
            folder = await conn.fetchrow(
                "SELECT id FROM folders WHERE id = $1 AND user_id = $2",
                folder_id, user_id
            )

            if not folder:
                logger.warning(f"Folder {folder_id} not found for user {user_id}")
                return False

            logger.info(f"Folder found: {folder}")

        # Update expert's folder_id
        result = await conn.execute(
            "UPDATE experts SET folder_id = $1, updated_at = $2 WHERE id = $3 AND user_id = $4",
            folder_id, now, expert_id, user_id
        )

        logger.info(f"Update result: {result}, Moved expert {expert_id} to folder {folder_id}")
        return True


async def move_material_to_folder(
    material_id: str,
    user_id: str,
    folder_id: Optional[str] = None
) -> bool:
    """
    Move material to a folder or remove from folder (if folder_id is None).

    Args:
        material_id: Material ID
        user_id: User ID
        folder_id: Folder ID or None to remove from folder

    Returns:
        True if updated, False if material/folder not found
    """
    logger.info(f"move_material_to_folder called: material_id={material_id}, user_id={user_id}, folder_id={folder_id}")
    pool = await get_pool()
    now = datetime.utcnow()

    async with pool.acquire() as conn:
        # Check if material exists and belongs to user (or is system material)
        material = await conn.fetchrow(
            "SELECT id, is_system FROM materials WHERE id = $1 AND (user_id = $2 OR is_system = true)",
            material_id, user_id
        )

        if not material:
            logger.warning(f"Material {material_id} not found for user {user_id}")
            return False

        logger.info(f"Material found: {material}")

        # If folder_id is provided, check if it exists and belongs to user
        if folder_id is not None:
            folder = await conn.fetchrow(
                "SELECT id FROM folders WHERE id = $1 AND user_id = $2",
                folder_id, user_id
            )

            if not folder:
                logger.warning(f"Folder {folder_id} not found for user {user_id}")
                return False

            logger.info(f"Folder found: {folder}")

        # Update material's folder_id (only for user materials, not system materials)
        if material["is_system"]:
            logger.warning(f"Cannot move system material {material_id} to folder")
            return False

        result = await conn.execute(
            "UPDATE materials SET folder_id = $1, updated_at = $2 WHERE id = $3 AND user_id = $4",
            folder_id, now, material_id, user_id
        )

        logger.info(f"Update result: {result}, Moved material {material_id} to folder {folder_id}")
        return True
