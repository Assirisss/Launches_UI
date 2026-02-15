"""Group service for database operations with PostgreSQL."""
import secrets
import string
import uuid
import logging
from datetime import datetime
from typing import Optional, List

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)


def _generate_invite_code(length: int = 8) -> str:
    """Generate a random invite code."""
    alphabet = string.ascii_uppercase + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))


async def init_groups_table():
    """Initialize the groups table and add group_id columns to related tables."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Create groups table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS groups (
                    id VARCHAR(255) PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    owner_id VARCHAR(255) NOT NULL UNIQUE,
                    invite_code VARCHAR(64) NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                )
            """)

            # Add group_id to related tables
            await conn.execute("""
                ALTER TABLE users ADD COLUMN IF NOT EXISTS group_id VARCHAR(255)
            """)
            await conn.execute("""
                ALTER TABLE system_prompts ADD COLUMN IF NOT EXISTS group_id VARCHAR(255)
            """)
            await conn.execute("""
                ALTER TABLE materials ADD COLUMN IF NOT EXISTS group_id VARCHAR(255)
            """)
            await conn.execute("""
                ALTER TABLE presentations ADD COLUMN IF NOT EXISTS group_id VARCHAR(255)
            """)
            await conn.execute("""
                ALTER TABLE presentation_templates ADD COLUMN IF NOT EXISTS group_id VARCHAR(255)
            """)

            # Create indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_groups_owner_id ON groups(owner_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_groups_invite_code ON groups(invite_code)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_users_group_id ON users(group_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_system_prompts_group_id ON system_prompts(group_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_materials_group_id ON materials(group_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_presentations_group_id ON presentations(group_id)
            """)

            # Add unique constraint for system_prompts: (block_name, group_id) combo
            # Drop old unique constraint on block_name alone, replace with composite
            await conn.execute("""
                DO $$ BEGIN
                    -- Drop old unique constraint if exists
                    IF EXISTS (
                        SELECT 1 FROM pg_constraint
                        WHERE conname = 'system_prompts_block_name_key'
                    ) THEN
                        ALTER TABLE system_prompts DROP CONSTRAINT system_prompts_block_name_key;
                    END IF;
                END $$
            """)
            await conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_system_prompts_block_group
                ON system_prompts(block_name, COALESCE(group_id, '__global__'))
            """)

            logger.info("Groups table and migrations initialized/verified")
    except Exception as e:
        logger.error(f"Error initializing groups table: {e}")
        raise


async def create_group(name: str, owner_id: str) -> dict:
    """Create a new group. The owner is automatically added as a member."""
    group_id = str(uuid.uuid4())
    invite_code = _generate_invite_code()
    now = datetime.utcnow()

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Check if owner already has a group
            existing = await conn.fetchrow(
                "SELECT id FROM groups WHERE owner_id = $1", owner_id
            )
            if existing:
                raise ValueError("User already owns a group")

            # Create group
            await conn.execute(
                """
                INSERT INTO groups (id, name, owner_id, invite_code, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                group_id, name, owner_id, invite_code, now, now
            )

            # Set owner's group_id
            await conn.execute(
                "UPDATE users SET group_id = $1 WHERE id = $2",
                group_id, owner_id
            )

            return {
                "id": group_id,
                "name": name,
                "owner_id": owner_id,
                "invite_code": invite_code,
                "member_count": 1,
                "created_at": now,
                "updated_at": now,
            }
    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Error creating group: {e}")
        raise


async def get_group(group_id: str) -> Optional[dict]:
    """Get a group by ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM groups WHERE id = $1", group_id
            )
            if not row:
                return None
            member_count = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE group_id = $1", group_id
            )
            return {
                "id": row["id"],
                "name": row["name"],
                "owner_id": row["owner_id"],
                "invite_code": row["invite_code"],
                "member_count": member_count or 0,
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
    except Exception as e:
        logger.error(f"Error getting group: {e}")
        raise


async def get_group_by_owner(owner_id: str) -> Optional[dict]:
    """Get a group by owner ID."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM groups WHERE owner_id = $1", owner_id
            )
            if not row:
                return None
            member_count = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE group_id = $1", row["id"]
            )
            return {
                "id": row["id"],
                "name": row["name"],
                "owner_id": row["owner_id"],
                "invite_code": row["invite_code"],
                "member_count": member_count or 0,
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
    except Exception as e:
        logger.error(f"Error getting group by owner: {e}")
        raise


async def get_group_by_invite_code(code: str) -> Optional[dict]:
    """Get a group by invite code."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM groups WHERE invite_code = $1", code
            )
            if not row:
                return None
            member_count = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE group_id = $1", row["id"]
            )
            return {
                "id": row["id"],
                "name": row["name"],
                "owner_id": row["owner_id"],
                "invite_code": row["invite_code"],
                "member_count": member_count or 0,
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
    except Exception as e:
        logger.error(f"Error getting group by invite code: {e}")
        raise


async def join_group(user_id: str, invite_code: str) -> dict:
    """Join a group by invite code."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Check if user is already in a group
            current_group = await conn.fetchval(
                "SELECT group_id FROM users WHERE id = $1", user_id
            )
            if current_group:
                raise ValueError("Вы уже состоите в группе. Сначала покиньте текущую группу.")

            # Find group by invite code
            group = await conn.fetchrow(
                "SELECT * FROM groups WHERE invite_code = $1", invite_code
            )
            if not group:
                raise ValueError("Неверный инвайт-код")

            # Add user to group
            await conn.execute(
                "UPDATE users SET group_id = $1 WHERE id = $2",
                group["id"], user_id
            )

            member_count = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE group_id = $1", group["id"]
            )

            return {
                "id": group["id"],
                "name": group["name"],
                "owner_id": group["owner_id"],
                "invite_code": group["invite_code"],
                "member_count": member_count or 0,
                "created_at": group["created_at"],
                "updated_at": group["updated_at"],
            }
    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Error joining group: {e}")
        raise


async def leave_group(user_id: str) -> bool:
    """Leave current group. Owner cannot leave."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Check if user is in a group
            group_id = await conn.fetchval(
                "SELECT group_id FROM users WHERE id = $1", user_id
            )
            if not group_id:
                raise ValueError("Вы не состоите в группе")

            # Check if user is owner
            owner_id = await conn.fetchval(
                "SELECT owner_id FROM groups WHERE id = $1", group_id
            )
            if owner_id == user_id:
                raise ValueError("Владелец группы не может её покинуть. Удалите группу вместо этого.")

            # Remove user from group
            await conn.execute(
                "UPDATE users SET group_id = NULL WHERE id = $1", user_id
            )
            return True
    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Error leaving group: {e}")
        raise


async def remove_member(group_id: str, user_id: str, admin_id: str) -> bool:
    """Remove a member from group. Only the group owner can do this."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Verify admin is the group owner
            owner_id = await conn.fetchval(
                "SELECT owner_id FROM groups WHERE id = $1", group_id
            )
            if not owner_id:
                raise ValueError("Группа не найдена")
            if owner_id != admin_id:
                raise ValueError("Только владелец группы может удалять участников")
            if user_id == admin_id:
                raise ValueError("Нельзя удалить себя из группы")

            # Remove member
            result = await conn.execute(
                "UPDATE users SET group_id = NULL WHERE id = $1 AND group_id = $2",
                user_id, group_id
            )
            updated = int(result.split()[-1]) if result else 0
            return updated > 0
    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Error removing member: {e}")
        raise


async def regenerate_invite_code(group_id: str, owner_id: str) -> str:
    """Regenerate invite code for a group. Only owner can do this."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Verify ownership
            actual_owner = await conn.fetchval(
                "SELECT owner_id FROM groups WHERE id = $1", group_id
            )
            if not actual_owner:
                raise ValueError("Группа не найдена")
            if actual_owner != owner_id:
                raise ValueError("Только владелец группы может перегенерировать код")

            new_code = _generate_invite_code()
            await conn.execute(
                "UPDATE groups SET invite_code = $1, updated_at = NOW() WHERE id = $2",
                new_code, group_id
            )
            return new_code
    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Error regenerating invite code: {e}")
        raise


async def get_group_members(group_id: str) -> List[dict]:
    """Get all members of a group."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, username, email, role, is_active, created_at FROM users WHERE group_id = $1 ORDER BY created_at",
                group_id
            )
            return [
                {
                    "id": row["id"],
                    "username": row["username"],
                    "email": row["email"],
                    "role": row["role"],
                    "is_active": row["is_active"],
                    "joined_at": row["created_at"],
                }
                for row in rows
            ]
    except Exception as e:
        logger.error(f"Error getting group members: {e}")
        raise


async def list_groups() -> List[dict]:
    """List all groups (super admin only)."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM groups ORDER BY created_at DESC"
            )
            result = []
            for row in rows:
                member_count = await conn.fetchval(
                    "SELECT COUNT(*) FROM users WHERE group_id = $1", row["id"]
                )
                result.append({
                    "id": row["id"],
                    "name": row["name"],
                    "owner_id": row["owner_id"],
                    "invite_code": row["invite_code"],
                    "member_count": member_count or 0,
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                })
            return result
    except Exception as e:
        logger.error(f"Error listing groups: {e}")
        raise


async def delete_group(group_id: str) -> bool:
    """Delete a group and remove all members from it."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Remove group_id from all members
            await conn.execute(
                "UPDATE users SET group_id = NULL WHERE group_id = $1", group_id
            )

            # Delete the group
            result = await conn.execute(
                "DELETE FROM groups WHERE id = $1", group_id
            )
            deleted = int(result.split()[-1]) if result else 0
            return deleted > 0
    except Exception as e:
        logger.error(f"Error deleting group: {e}")
        raise


async def get_user_group_info(user_id: str) -> Optional[dict]:
    """Get group info for a user (by their group_id)."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            group_id = await conn.fetchval(
                "SELECT group_id FROM users WHERE id = $1", user_id
            )
            if not group_id:
                return None
            return await get_group(group_id)
    except Exception as e:
        logger.error(f"Error getting user group info: {e}")
        raise
