"""Workspace todos router."""
import logging
from typing import List

from fastapi import APIRouter, HTTPException, Depends, status

from backend.app.core.dependencies import get_current_user
from backend.app.models.todos import TodoCreate, TodoUpdate, TodoResponse
from backend.app.services import todo_service

router = APIRouter(prefix="/todos", tags=["Todos"])

logger = logging.getLogger(__name__)


@router.get("", response_model=List[TodoResponse])
async def get_todos(current_user: dict = Depends(get_current_user)):
    """Get all todos for the current user."""
    try:
        todos = await todo_service.get_todos(current_user["id"])
        return todos
    except Exception as e:
        logger.error(f"Error getting todos: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("", response_model=TodoResponse, status_code=status.HTTP_201_CREATED)
async def create_todo(data: TodoCreate, current_user: dict = Depends(get_current_user)):
    """Create a new todo item."""
    try:
        todo = await todo_service.create_todo(current_user["id"], data.title)
        return todo
    except Exception as e:
        logger.error(f"Error creating todo: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/{todo_id}", response_model=TodoResponse)
async def update_todo(todo_id: str, data: TodoUpdate, current_user: dict = Depends(get_current_user)):
    """Update a todo item."""
    try:
        todo = await todo_service.update_todo(
            todo_id=todo_id,
            user_id=current_user["id"],
            title=data.title,
            completed=data.completed,
            sort_order=data.sort_order,
        )
        if not todo:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating todo: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_todo(todo_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a todo item."""
    try:
        deleted = await todo_service.delete_todo(todo_id, current_user["id"])
        if not deleted:
            raise HTTPException(status_code=404, detail="Todo not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting todo: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.patch("/{todo_id}/toggle", response_model=TodoResponse)
async def toggle_todo(todo_id: str, current_user: dict = Depends(get_current_user)):
    """Toggle completed state of a todo item."""
    try:
        todo = await todo_service.toggle_todo(todo_id, current_user["id"])
        if not todo:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error toggling todo: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
