"""Authentication and user management router."""
import logging
from typing import List
from datetime import datetime
from fastapi import APIRouter, HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.app.models.user import (
    UserCreate, UserLogin, UserResponse, Token, UserRole
)
from backend.app.services.user_service import (
    create_user, list_users, count_users, get_user_by_username, get_user_by_email
)
from backend.app.services.auth_service import login_user, get_current_user_from_token
from backend.app.services.rate_limit_service import (
    check_rate_limit, record_failed_attempt, clear_rate_limit
)
from backend.app.services.lightrag_workspace_service import initialize_workspace_for_user
from backend.app.core.dependencies import get_current_user

router = APIRouter(tags=["Authentication"])
security = HTTPBearer()

logger = logging.getLogger(__name__)


@router.post("/auth/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register_user(user_data: UserCreate):
    """
    Register a new user.

    First registered user becomes admin automatically.
    """
    try:
        # Check if username already exists
        existing_user = await get_user_by_username(user_data.username)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already registered"
            )

        # Check if email already exists
        existing_email = await get_user_by_email(user_data.email)
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )

        # Check if this is the first user (becomes admin)
        total_users = await count_users()
        role = UserRole.ADMIN if total_users == 0 else UserRole.USER

        # Create user
        user = await create_user(
            username=user_data.username,
            email=user_data.email,
            password=user_data.password,
            role=role
        )

        # Initialize LightRAG workspace for the new user
        # This creates the workspace storage structures in LightRAG
        # Workspace identifier is the user's ID
        workspace_initialized = await initialize_workspace_for_user(user["id"])
        if workspace_initialized:
            logger.info(f"LightRAG workspace initialized for user: {user_data.username} (id: {user['id']})")
        else:
            logger.warning(
                f"LightRAG workspace initialization deferred for user: {user_data.username} "
                f"(id: {user['id']}). Workspace will be created on first use."
            )

        # Login and return token
        token_data = await login_user(user_data.email, user_data.password)

        if not token_data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to login after registration"
            )

        logger.info(f"New user registered: {user_data.username} (role: {role.value})")
        return token_data

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error registering user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register user: {str(e)}"
        )


def get_client_ip(request: Request) -> str:
    """
    Get client IP address from request.
    Handles X-Forwarded-For header for proxied requests.
    """
    # Check X-Forwarded-For header first (for proxied requests)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        # X-Forwarded-For can contain multiple IPs, take the first one
        ip = forwarded.split(",")[0].strip()
        return ip
    
    # Check X-Real-IP header (alternative proxy header)
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    
    # Fall back to direct connection IP
    if request.client:
        return request.client.host
    
    return "unknown"


@router.post("/auth/login", response_model=Token)
async def login(user_data: UserLogin, request: Request):
    """Login with email and password with rate limiting protection."""
    try:
        # Get client IP address
        ip_address = get_client_ip(request)
        email = user_data.email
        
        # Check rate limit before attempting authentication
        is_blocked, blocked_until = await check_rate_limit(email, ip_address)
        
        if is_blocked and blocked_until:
            # Calculate remaining time
            now = datetime.utcnow()
            remaining_seconds = int((blocked_until - now).total_seconds())
            remaining_minutes = max(1, remaining_seconds // 60)
            
            logger.warning(
                f"Login attempt blocked for email={email}, ip={ip_address}. "
                f"Blocked for {remaining_minutes} more minute(s)"
            )
            
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many failed login attempts. Please try again in {remaining_minutes} minute(s).",
            )
        
        # Attempt authentication
        token_data = await login_user(email, user_data.password)

        if not token_data:
            # Record failed attempt
            await record_failed_attempt(email, ip_address)
            logger.warning(f"Failed login attempt for email={email}, ip={ip_address}")
            
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Successful login - clear rate limit records
        await clear_rate_limit(email, ip_address)
        logger.info(f"User logged in successfully: {email} from {ip_address}")
        return token_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during login: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to login: {str(e)}"
        )


@router.get("/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """Get current user information."""
    return {
        "id": current_user["id"],
        "username": current_user["username"],
        "email": current_user["email"],
        "role": current_user["role"],
        "is_active": current_user["is_active"],
        "created_at": current_user["created_at"],
        "updated_at": current_user["updated_at"]
    }


@router.get("/users", response_model=List[UserResponse])
async def get_users(current_user: dict = Depends(get_current_user)):
    """
    Get list of all users.

    In future: can be restricted to admin only.
    """
    try:
        users = await list_users()
        return users
    except Exception as e:
        logger.error(f"Error getting users: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve users: {str(e)}"
        )
