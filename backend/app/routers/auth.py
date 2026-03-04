"""Authentication and user management router."""
import logging
from typing import List
from datetime import datetime
from fastapi import APIRouter, HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.app.models.user import (
    UserCreate, UserLogin, UserResponse, Token, UserRole,
    EmailVerificationCode, EmailVerificationStatus, RegistrationResponse,
    ChangePasswordRequest, ChangePasswordResponse,
    ForgotPasswordRequest, ForgotPasswordResponse, VerifyResetCodeRequest,
    ResetPasswordRequest, ResetPasswordResponse
)
from backend.app.services.user_service import (
    create_user, list_users, count_users, get_user_by_username, get_user_by_email, get_user_by_id,
    update_user, authenticate_user
)
from backend.app.services.auth_service import login_user, get_current_user_from_token
from backend.app.services.rate_limit_service import (
    check_rate_limit, record_failed_attempt, clear_rate_limit
)
from backend.app.services.email_verification_service import (
    create_verification_request, verify_code, resend_code,
    check_resend_availability, get_verification_status
)
from backend.app.services.email_service import send_verification_code, send_password_reset_code
from backend.app.services.password_reset_service import (
    create_password_reset_request, verify_reset_code,
    reset_password_with_code, resend_reset_code, get_reset_status
)
from backend.app.services.lightrag_workspace_service import initialize_workspace_for_user
from backend.app.core.dependencies import get_current_user

router = APIRouter(tags=["Authentication"])
security = HTTPBearer()

logger = logging.getLogger(__name__)


@router.post("/auth/register", response_model=RegistrationResponse, status_code=status.HTTP_201_CREATED)
async def register_user(user_data: UserCreate):
    """
    Register a new user (requires email verification).

    First registered user becomes admin automatically.
    Creates unverified account and sends verification code to email.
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

        # Create unverified user (email verification only during registration)
        user = await create_user(
            username=user_data.username,
            email=user_data.email,
            password=user_data.password,
            role=role,
            is_verified=False,
            terms_accepted_at=datetime.utcnow()
        )

        # Generate and send verification code
        code = await create_verification_request(user["id"], user_data.email)
        
        # Send verification email
        email_sent = await send_verification_code(
            email=user_data.email,
            code=code,
            username=user_data.username
        )
        
        if not email_sent:
            logger.warning(f"Failed to send verification email to {user_data.email}, but user created")

        logger.info(f"New user registered (unverified): {user_data.username} (role: {role.value})")
        
        return RegistrationResponse(
            user_id=user["id"],
            email=user_data.email,
            message=f"Registration successful! Verification code sent to {user_data.email}"
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error registering user: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register user"
        )


@router.post("/auth/verify-email", response_model=Token)
async def verify_email(verification_data: EmailVerificationCode):
    """
    Verify email address with the code sent to user.
    Returns auth token on success.
    """
    try:
        user_id = verification_data.user_id
        code = verification_data.code
        
        # Verify the code
        success, error_message, attempts_left = await verify_code(user_id, code)
        
        if not success:
            # Return appropriate status code based on error
            if "blocked" in error_message.lower() or "too many" in error_message.lower():
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=error_message
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=error_message
                )
        
        # Get user info
        user = await get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Initialize LightRAG workspace for the verified user
        workspace_initialized = await initialize_workspace_for_user(user["id"])
        if workspace_initialized:
            logger.info(f"LightRAG workspace initialized for verified user: {user['username']} (id: {user['id']})")
        else:
            logger.warning(
                f"LightRAG workspace initialization deferred for user: {user['username']} "
                f"(id: {user['id']}). Workspace will be created on first use."
            )
        
        # Since we can't authenticate with empty password, create token directly
        from datetime import timedelta
        from backend.app.core.security import create_access_token, ACCESS_TOKEN_EXPIRE_MINUTES
        
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={
                "user_id": user["id"],
                "username": user["username"],
                "role": user["role"]
            },
            expires_delta=access_token_expires
        )
        
        logger.info(f"Email verified successfully for user: {user['email']}")
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "id": user["id"],
                "username": user["username"],
                "email": user["email"],
                "role": user["role"],
                "is_active": user["is_active"],
                "is_verified": user["is_verified"],
                "group_id": user.get("group_id"),
                "created_at": user["created_at"],
                "updated_at": user["updated_at"]
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error verifying email: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify email"
        )


@router.post("/auth/resend-verification")
async def resend_verification(user_id: str):
    """
    Resend verification code to user's email.
    Has a cooldown period of 60 seconds between sends.
    """
    try:
        # Get user info
        user = await get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        if user["is_verified"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already verified"
            )
        
        # Resend code
        success, error_message, new_code = await resend_code(user_id, user["email"])
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=error_message
            )
        
        # Send email
        email_sent = await send_verification_code(
            email=user["email"],
            code=new_code,
            username=user["username"]
        )
        
        if not email_sent:
            logger.warning(f"Failed to send verification email to {user['email']}")
        
        logger.info(f"Verification code resent to {user['email']}")
        
        return {
            "message": f"Verification code sent to {user['email']}",
            "success": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resending verification code: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to resend verification code"
        )


@router.get("/auth/verification-status/{user_id}", response_model=EmailVerificationStatus)
async def get_user_verification_status(user_id: str):
    """
    Get verification status for a user.
    Returns information about attempts left, expiration time, etc.
    """
    try:
        status_info = await get_verification_status(user_id)
        return status_info
        
    except Exception as e:
        logger.error(f"Error getting verification status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get verification status"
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
        logger.error(f"Error during login: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to login"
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
        "is_verified": current_user.get("is_verified", False),
        "group_id": current_user.get("group_id"),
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
        # Admin sees users from their group, super_admin sees all
        user_role = current_user.get("role")
        user_group_id = current_user.get("group_id")

        if user_role == "super_admin":
            users = await list_users()
        elif user_role in ["admin", "pro"] and user_group_id:
            users = await list_users(group_id=user_group_id)
        else:
            # Regular users without group can only see themselves
            users = [current_user]
        return users
    except Exception as e:
        logger.error(f"Error getting users: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve users"
        )


@router.post("/auth/change-password", response_model=ChangePasswordResponse)
async def change_password(
    password_data: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Change user password.

    Requires authentication. User must provide their current password
    and the new password they want to set.
    """
    try:
        # Verify old password
        user = await authenticate_user(current_user["email"], password_data.old_password)

        if not user:
            logger.warning(f"Failed password change attempt for user {current_user['username']}: incorrect old password")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incorrect old password"
            )

        # Update password
        updated_user = await update_user(
            user_id=current_user["id"],
            password=password_data.new_password
        )

        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update password"
            )

        logger.info(f"Password changed successfully for user: {current_user['username']}")

        return ChangePasswordResponse(
            message="Password changed successfully"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error changing password: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to change password"
        )


@router.post("/auth/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(request_data: ForgotPasswordRequest):
    """
    Request password reset code.
    Sends a 6-digit code to the user's email.
    """
    try:
        # Check if user exists
        user = await get_user_by_email(request_data.email)
        if not user:
            # Don't reveal that email doesn't exist
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="If this email is registered, you will receive a password reset code"
            )

        # Generate and send reset code
        code = await create_password_reset_request(user["id"], request_data.email)

        # Send reset email
        email_sent = await send_password_reset_code(
            email=request_data.email,
            code=code,
            username=user["username"]
        )

        if not email_sent:
            logger.warning(f"Failed to send password reset email to {request_data.email}")

        logger.info(f"Password reset requested for: {request_data.email}")

        return ForgotPasswordResponse(
            user_id=user["id"],
            email=request_data.email,
            message=f"Password reset code sent to {request_data.email}"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in forgot password: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process password reset request"
        )


@router.post("/auth/verify-reset-code")
async def verify_password_reset_code(request_data: VerifyResetCodeRequest):
    """
    Verify password reset code without resetting password.
    This is an optional step to check code validity before asking for new password.
    """
    try:
        success, error_message, attempts_left = await verify_reset_code(
            request_data.user_id,
            request_data.code
        )

        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_message
            )

        return {
            "success": True,
            "message": "Reset code verified successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error verifying reset code: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify reset code"
        )


@router.post("/auth/reset-password", response_model=ResetPasswordResponse)
async def reset_password(request_data: ResetPasswordRequest):
    """
    Reset password with verified code.
    """
    try:
        success, error_message = await reset_password_with_code(
            request_data.user_id,
            request_data.code,
            request_data.new_password
        )

        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_message
            )

        logger.info(f"Password reset successful for user_id: {request_data.user_id}")

        return ResetPasswordResponse(
            message="Password has been reset successfully"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting password: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reset password"
        )


@router.post("/auth/resend-reset-code")
async def resend_password_reset_code(user_id: str):
    """
    Resend password reset code.
    """
    try:
        # Get user info
        user = await get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        # Resend code
        success, error_message, new_code = await resend_reset_code(user_id, user["email"])

        if not success:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=error_message
            )

        # Send email
        email_sent = await send_password_reset_code(
            email=user["email"],
            code=new_code,
            username=user["username"]
        )

        if not email_sent:
            logger.warning(f"Failed to send password reset email to {user['email']}")

        logger.info(f"Password reset code resent to {user['email']}")

        return {
            "message": f"Reset code sent to {user['email']}",
            "success": True
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resending reset code: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to resend reset code"
        )


@router.get("/auth/reset-status/{user_id}")
async def get_password_reset_status(user_id: str):
    """
    Get password reset status for a user.
    """
    try:
        status_data = await get_reset_status(user_id)
        return status_data

    except Exception as e:
        logger.error(f"Error getting reset status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get reset status"
        )
