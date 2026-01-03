"""Service for managing LightRAG workspaces."""
import os
import httpx
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# LightRAG server URL (internal Docker network)
LIGHTRAG_SERVER_URL = os.getenv("LIGHTRAG_URL", os.getenv("LIGHTRAG_SERVER_URL", "http://lightrag:9621"))


async def initialize_workspace_for_user(user_id: str) -> bool:
    """
    Initialize a LightRAG workspace for a new user.
    
    This function makes a simple request to LightRAG API with the user's workspace
    header to trigger workspace initialization. LightRAG automatically creates
    workspace storage structures on first access.
    
    Args:
        user_id: User ID to use as workspace identifier
        
    Returns:
        True if workspace was initialized successfully, False otherwise
    """
    try:
        # Make a simple request to LightRAG to initialize the workspace
        # Using /auth-status endpoint as it's lightweight and doesn't require authentication
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{LIGHTRAG_SERVER_URL}/auth-status",
                headers={
                    "LIGHTRAG-WORKSPACE": str(user_id)
                }
            )
            
            if response.status_code in [200, 401]:  # 401 is OK for guest mode
                logger.info(f"LightRAG workspace initialized for user_id={user_id}")
                return True
            else:
                logger.warning(
                    f"LightRAG workspace initialization returned status {response.status_code} "
                    f"for user_id={user_id}"
                )
                return False
                
    except httpx.ConnectError:
        logger.warning(
            f"LightRAG server is not available. Workspace will be created on first use "
            f"for user_id={user_id}"
        )
        # Don't fail registration if LightRAG is temporarily unavailable
        # Workspace will be created automatically on first use
        return False
    except httpx.TimeoutException:
        logger.warning(
            f"LightRAG server timeout during workspace initialization for user_id={user_id}"
        )
        return False
    except Exception as e:
        logger.error(
            f"Error initializing LightRAG workspace for user_id={user_id}: {e}"
        )
        # Don't fail registration if workspace initialization fails
        # Workspace will be created automatically on first use
        return False

