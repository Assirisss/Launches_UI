"""Content plan management router."""
import logging
import sys
from pathlib import Path
from typing import List
from fastapi import APIRouter, HTTPException, status, Depends

# Handle imports - support both direct import and package import
try:
    from backend.app.models.content_plan import (
        ContentPlanPostCreate,
        ContentPlanPostUpdate,
        ContentPlanPostResponse
    )
    from backend.app.services.content_plan_service import (
        create_content_plan_post,
        get_content_plan_post,
        list_content_plan_posts,
        update_content_plan_post,
        delete_content_plan_post,
    )
    from backend.app.core.dependencies import get_current_user
except ImportError:
    # Fallback for direct file import
    backend_path = Path(__file__).parent.parent.parent
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    from app.models.content_plan import (
        ContentPlanPostCreate,
        ContentPlanPostUpdate,
        ContentPlanPostResponse
    )
    from app.services.content_plan_service import (
        create_content_plan_post,
        get_content_plan_post,
        list_content_plan_posts,
        update_content_plan_post,
        delete_content_plan_post,
    )
    from app.core.dependencies import get_current_user

router = APIRouter(prefix="/content-plan", tags=["Content Plan"])

logger = logging.getLogger(__name__)


# Note: More specific routes (with /posts/{post_id}) must come BEFORE routes with /{expert_id}/posts
# to avoid FastAPI routing conflicts

@router.get("/posts/{post_id}", response_model=ContentPlanPostResponse)
async def get_content_plan_post_by_id(post_id: str, current_user: dict = Depends(get_current_user)):
    """Get a content plan post by ID for the current user."""
    try:
        post = await get_content_plan_post(post_id, current_user["id"])
        if not post:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Content plan post with id {post_id} not found"
            )
        return post
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting content plan post: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve content plan post"
        )


@router.put("/posts/{post_id}", response_model=ContentPlanPostResponse)
async def update_content_plan_post_by_id(post_id: str, post_data: ContentPlanPostUpdate, current_user: dict = Depends(get_current_user)):
    """Update a content plan post for the current user."""
    try:
        # Check if post exists
        existing = await get_content_plan_post(post_id, current_user["id"])
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Content plan post with id {post_id} not found"
            )

        # Always update parent_post_id if it's in the request (can be None to remove connection)
        # Check if parent_post_id was provided in the request body
        request_data = post_data.model_dump(exclude_unset=True) if hasattr(post_data, 'model_dump') else post_data.dict(exclude_unset=True)
        update_parent = 'parent_post_id' in request_data
        parent_post_id_value = post_data.parent_post_id if update_parent else None

        post = await update_content_plan_post(
            post_id=post_id,
            user_id=current_user["id"],
            title=post_data.title,
            text=post_data.text,
            publish_date=post_data.publish_date,
            parent_post_id=parent_post_id_value,
            update_parent=update_parent
        )
        return post
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating content plan post: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update content plan post"
        )


@router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_content_plan_post_by_id(post_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a content plan post for the current user."""
    try:
        deleted = await delete_content_plan_post(post_id, current_user["id"])
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Content plan post with id {post_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting content plan post: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete content plan post"
        )


@router.get("/posts", response_model=List[ContentPlanPostResponse])
async def get_all_content_plan_posts(current_user: dict = Depends(get_current_user)):
    """Get list of all content plan posts for the current user."""
    try:
        posts = await list_content_plan_posts(current_user["id"])
        logger.info(f"Retrieved {len(posts)} content plan posts")
        return posts
    except Exception as e:
        logger.error(f"Error getting content plan posts: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve content plan posts"
        )


@router.post("/posts", response_model=ContentPlanPostResponse, status_code=status.HTTP_201_CREATED)
async def create_content_plan_post_endpoint(post_data: ContentPlanPostCreate, current_user: dict = Depends(get_current_user)):
    """Create a new content plan post for the current user."""
    try:
        post = await create_content_plan_post(
            title=post_data.title,
            text=post_data.text,
            publish_date=post_data.publish_date,
            user_id=current_user["id"],
            parent_post_id=post_data.parent_post_id
        )
        return post
    except Exception as e:
        logger.error(f"Error creating content plan post: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create content plan post"
        )

