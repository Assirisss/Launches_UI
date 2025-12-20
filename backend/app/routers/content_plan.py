"""Content plan management router."""
import logging
import sys
from pathlib import Path
from typing import List
from fastapi import APIRouter, HTTPException, status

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

router = APIRouter(prefix="/content-plan", tags=["Content Plan"])

logger = logging.getLogger(__name__)


# Note: More specific routes (with /posts/{post_id}) must come BEFORE routes with /{expert_id}/posts
# to avoid FastAPI routing conflicts

@router.get("/posts/{post_id}", response_model=ContentPlanPostResponse)
async def get_content_plan_post_by_id(post_id: str):
    """Get a content plan post by ID."""
    try:
        post = await get_content_plan_post(post_id)
        if not post:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Content plan post with id {post_id} not found"
            )
        return post
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting content plan post: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve content plan post: {str(e)}"
        )


@router.put("/posts/{post_id}", response_model=ContentPlanPostResponse)
async def update_content_plan_post_by_id(post_id: str, post_data: ContentPlanPostUpdate):
    """Update a content plan post."""
    try:
        # Check if post exists
        existing = await get_content_plan_post(post_id)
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
        logger.error(f"Error updating content plan post: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update content plan post: {str(e)}"
        )


@router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_content_plan_post_by_id(post_id: str):
    """Delete a content plan post."""
    try:
        deleted = await delete_content_plan_post(post_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Content plan post with id {post_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting content plan post: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete content plan post: {str(e)}"
        )


@router.get("/experts/{expert_id}/posts", response_model=List[ContentPlanPostResponse])
async def get_expert_content_plan_posts(expert_id: str):
    """Get list of all content plan posts for an expert."""
    try:
        posts = await list_content_plan_posts(expert_id=expert_id)
        return posts
    except Exception as e:
        logger.error(f"Error getting content plan posts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve content plan posts: {str(e)}"
        )


@router.post("/experts/{expert_id}/posts", response_model=ContentPlanPostResponse, status_code=status.HTTP_201_CREATED)
async def create_expert_content_plan_post(expert_id: str, post_data: ContentPlanPostCreate):
    """Create a new content plan post for an expert."""
    try:
        # Override expert_id from URL to ensure consistency
        post = await create_content_plan_post(
            title=post_data.title,
            text=post_data.text,
            publish_date=post_data.publish_date,
            expert_id=expert_id,
            parent_post_id=post_data.parent_post_id
        )
        return post
    except Exception as e:
        logger.error(f"Error creating content plan post: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create content plan post: {str(e)}"
        )


