"""FastAPI dependencies for authentication and usage quotas."""
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.app.services.auth_service import get_current_user_from_token

security = HTTPBearer()
security_optional = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """
    Dependency to get current authenticated user from JWT token.

    Usage:
        @router.get("/protected")
        async def protected_route(current_user: dict = Depends(get_current_user)):
            return {"user": current_user["username"]}
    """
    token = credentials.credentials

    user = await get_current_user_from_token(token)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )

    return user


async def get_current_active_admin(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """
    Dependency to ensure current user is an admin or super admin.

    Usage:
        @router.post("/admin-only")
        async def admin_route(admin_user: dict = Depends(get_current_active_admin)):
            return {"admin": admin_user["username"]}
    """
    if current_user.get("role") not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )

    return current_user


async def get_current_active_pro_or_admin(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """
    Dependency to ensure current user is pro, admin, or super admin.

    Usage:
        @router.post("/pro-feature")
        async def pro_route(user: dict = Depends(get_current_active_pro_or_admin)):
            return {"user": user["username"]}
    """
    if current_user.get("role") not in ["pro", "admin", "super_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Pro or admin access required"
        )

    return current_user


async def require_super_admin(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Dependency to ensure current user is a super admin."""
    if current_user.get("role") != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin access required"
        )
    return current_user


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_optional)
) -> Optional[dict]:
    """
    Dependency to get current authenticated user from JWT token (optional).
    Returns None if no token is provided or token is invalid.

    Usage:
        @router.get("/optional-auth")
        async def optional_auth_route(current_user: Optional[dict] = Depends(get_current_user_optional)):
            if current_user:
                return {"user": current_user["username"]}
            return {"user": "anonymous"}
    """
    import logging
    logger = logging.getLogger(__name__)

    if not credentials:
        logger.debug("get_current_user_optional: No credentials provided")
        return None

    try:
        token = credentials.credentials
        logger.debug(f"get_current_user_optional: Validating token")
        user = await get_current_user_from_token(token)

        if user:
            logger.debug(
                f"get_current_user_optional: User found: {user.get('username')}, "
                f"active: {user.get('is_active')}, id: {user.get('id')}"
            )
            if user.get("is_active"):
                return user
        else:
            logger.debug("get_current_user_optional: User not found from token")
    except Exception as e:
        # If token is invalid, return None instead of raising exception
        logger.debug(f"get_current_user_optional: Exception during token validation: {e}")
        pass

    return None


def make_quota_dependency(usage_type: str, endpoint_name: str):
    """
    Create a dependency that checks usage quota before allowing the request.

    Super admins bypass all limits. Usage is recorded before the actual LLM call.
    Returns the current_user dict (same as get_current_user).
    """
    async def _check_quota(current_user: dict = Depends(get_current_user)) -> dict:
        from backend.app.services.usage_service import check_quota, record_usage

        # Always record usage for all users (including super_admin)
        await record_usage(current_user["id"], usage_type, endpoint_name)

        # Super admins bypass limits
        if current_user.get("role") == "super_admin":
            return current_user

        quota = await check_quota(current_user["id"], usage_type)
        if not quota["allowed"]:
            detail = "Лимит запросов исчерпан."
            if quota["daily_limit"] is not None and quota["daily_used"] >= quota["daily_limit"]:
                detail += f" Дневной лимит: {quota['daily_limit']}."
            if quota["monthly_limit"] is not None and quota["monthly_used"] >= quota["monthly_limit"]:
                detail += f" Месячный лимит: {quota['monthly_limit']}."
            raise HTTPException(status_code=429, detail=detail)

        return current_user

    return _check_quota
