"""Telegram bot management router (admin only)."""
import logging
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import io

from backend.app.core.dependencies import get_current_user, get_current_active_pro_or_admin
from backend.app.services import telegram_bot_service as bot_service
from backend.app.services import bot_question_service as question_service
from backend.app.services import bot_response_service as response_service

router = APIRouter(prefix="/telegram-bot", tags=["Telegram Bot Management"])

logger = logging.getLogger(__name__)


# === Pydantic Models ===

class QuestionOptionCreate(BaseModel):
    """Question option creation model."""
    option_text: str
    option_order: int


class QuestionCreate(BaseModel):
    """Question creation model."""
    question_text: str
    question_order: int
    options: List[QuestionOptionCreate]


class BotCreate(BaseModel):
    """Bot creation model."""
    name: str
    bot_token: str
    questions: List[QuestionCreate]

    # Customizable messages
    welcome_message: str = "Добро пожаловать! 👋"
    completion_message: str = "Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены."
    completion_media_id: Optional[str] = None  # UUID материала из materials
    completion_media_type: Optional[str] = None  # 'photo', 'video', 'document'
    already_completed_message: str = "Вы уже прошли опрос. Спасибо за участие! ✅"


class BotUpdate(BaseModel):
    """Bot update model."""
    name: Optional[str] = None
    bot_token: Optional[str] = None

    # Customizable messages
    welcome_message: Optional[str] = None
    completion_message: Optional[str] = None
    completion_media_id: Optional[str] = None
    completion_media_type: Optional[str] = None
    already_completed_message: Optional[str] = None


class QuestionUpdate(BaseModel):
    """Question update model."""
    question_text: Optional[str] = None
    question_order: Optional[int] = None
    options: Optional[List[QuestionOptionCreate]] = None


class QuestionReorder(BaseModel):
    """Question reorder model."""
    question_orders: Dict[str, int]


# === Bot Configuration Endpoints ===

@router.post("")
async def create_bot(
    bot_data: BotCreate,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Create bot configuration with questions.

    Admin only. Only one bot allowed per system.

    Args:
        bot_data: Bot configuration with name, token, and questions

    Returns:
        Created bot configuration
    """
    try:
        # Create bot
        bot = await bot_service.create_bot_config(
            name=bot_data.name,
            bot_token=bot_data.bot_token,
            admin_user_id=admin_user["id"],
            welcome_message=bot_data.welcome_message,
            completion_message=bot_data.completion_message,
            completion_media_id=bot_data.completion_media_id,
            completion_media_type=bot_data.completion_media_type,
            already_completed_message=bot_data.already_completed_message
        )

        # Create questions
        for q_data in bot_data.questions:
            options = [
                {
                    "option_text": opt.option_text,
                    "option_order": opt.option_order
                }
                for opt in q_data.options
            ]

            await question_service.create_question(
                bot_id=bot["id"],
                admin_user_id=admin_user["id"],
                question_text=q_data.question_text,
                question_order=q_data.question_order,
                options=options
            )

        logger.info(f"Bot created by admin {admin_user['id']}: {bot['id']}")

        return {
            "message": "Bot created successfully",
            "bot": bot
        }

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating bot: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error creating bot: {str(e)}"
        )


@router.get("")
async def get_bot(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Get current bot configuration.

    Admin only.

    Returns:
        Bot configuration or 404 if not found
    """
    try:
        bot = await bot_service.get_bot_config(admin_user["id"])

        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        # Get questions
        questions = await question_service.get_questions_by_bot(bot["id"])

        return {
            "bot": bot,
            "questions": questions
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting bot: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting bot: {str(e)}"
        )


@router.put("")
async def update_bot(
    bot_data: BotUpdate,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Update bot configuration.

    Admin only. Bot must be stopped to update.

    Args:
        bot_data: Updated bot data

    Returns:
        Updated bot configuration
    """
    try:
        bot = await bot_service.update_bot_config(
            admin_user["id"],
            name=bot_data.name,
            bot_token=bot_data.bot_token,
            welcome_message=bot_data.welcome_message,
            completion_message=bot_data.completion_message,
            completion_media_id=bot_data.completion_media_id,
            completion_media_type=bot_data.completion_media_type,
            already_completed_message=bot_data.already_completed_message
        )

        logger.info(f"Bot updated by admin {admin_user['id']}")

        return {
            "message": "Bot updated successfully",
            "bot": bot
        }

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating bot: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error updating bot: {str(e)}"
        )


@router.delete("")
async def delete_bot(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Delete bot configuration.

    Admin only. Bot must be stopped to delete.

    Returns:
        Success message
    """
    try:
        deleted = await bot_service.delete_bot_config(admin_user["id"])

        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot found to delete"
            )

        logger.info(f"Bot deleted by admin {admin_user['id']}")

        return {"message": "Bot deleted successfully"}

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting bot: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting bot: {str(e)}"
        )


# === Bot Control Endpoints ===

@router.post("/start")
async def start_bot(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Start bot Docker container.

    Admin only.

    Returns:
        Status with container_id and started_at
    """
    try:
        result = await bot_service.start_bot_container(admin_user["id"])

        logger.info(f"Bot started by admin {admin_user['id']}")

        return {
            "message": "Bot started successfully",
            **result
        }

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error starting bot: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error starting bot: {str(e)}"
        )


@router.post("/stop")
async def stop_bot(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Stop and remove bot Docker container.

    Admin only.

    Returns:
        Status with stopped_at
    """
    try:
        result = await bot_service.stop_bot_container(admin_user["id"])

        logger.info(f"Bot stopped by admin {admin_user['id']}")

        return {
            "message": "Bot stopped successfully",
            **result
        }

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error stopping bot: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error stopping bot: {str(e)}"
        )


@router.get("/status")
async def get_status(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Get bot status.

    Admin only.

    Returns:
        Bot status with container info
    """
    try:
        status_info = await bot_service.get_bot_status(admin_user["id"])

        return status_info

    except Exception as e:
        logger.error(f"Error getting bot status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting bot status: {str(e)}"
        )


# === Questions Management Endpoints ===

@router.post("/questions")
async def add_question(
    question: QuestionCreate,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Add new question to bot.

    Admin only. Bot must be stopped.

    Args:
        question: Question data with options

    Returns:
        Created question
    """
    try:
        bot = await bot_service.get_bot_config(admin_user["id"])
        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        options = [
            {
                "option_text": opt.option_text,
                "option_order": opt.option_order
            }
            for opt in question.options
        ]

        created_question = await question_service.create_question(
            bot_id=bot["id"],
            admin_user_id=admin_user["id"],
            question_text=question.question_text,
            question_order=question.question_order,
            options=options
        )

        logger.info(f"Question added by admin {admin_user['id']}")

        return {
            "message": "Question added successfully",
            "question": created_question
        }

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding question: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error adding question: {str(e)}"
        )


@router.put("/questions/{question_id}")
async def update_question_endpoint(
    question_id: str,
    question: QuestionUpdate,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Update question.

    Admin only. Bot must be stopped.

    Args:
        question_id: Question ID
        question: Updated question data

    Returns:
        Updated question
    """
    try:
        options = None
        if question.options is not None:
            options = [
                {
                    "option_text": opt.option_text,
                    "option_order": opt.option_order
                }
                for opt in question.options
            ]

        updated_question = await question_service.update_question(
            question_id=question_id,
            admin_user_id=admin_user["id"],
            question_text=question.question_text,
            question_order=question.question_order,
            options=options
        )

        logger.info(f"Question updated by admin {admin_user['id']}: {question_id}")

        return {
            "message": "Question updated successfully",
            "question": updated_question
        }

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating question: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error updating question: {str(e)}"
        )


@router.delete("/questions/{question_id}")
async def delete_question_endpoint(
    question_id: str,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Delete question.

    Admin only. Bot must be stopped.

    Args:
        question_id: Question ID

    Returns:
        Success message
    """
    try:
        deleted = await question_service.delete_question(question_id, admin_user["id"])

        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Question {question_id} not found"
            )

        logger.info(f"Question deleted by admin {admin_user['id']}: {question_id}")

        return {"message": "Question deleted successfully"}

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting question: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting question: {str(e)}"
        )


@router.get("/questions")
async def list_questions(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Get all questions for bot.

    Admin only.

    Returns:
        List of questions with options
    """
    try:
        bot = await bot_service.get_bot_config(admin_user["id"])
        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        questions = await question_service.get_questions_by_bot(bot["id"])

        return {
            "questions": questions,
            "count": len(questions)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting questions: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting questions: {str(e)}"
        )


@router.put("/questions/reorder")
async def reorder_questions(
    reorder_data: QuestionReorder,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Reorder questions.

    Admin only. Bot must be stopped.

    Args:
        reorder_data: Mapping of question_id to new question_order

    Returns:
        Updated list of questions
    """
    try:
        bot = await bot_service.get_bot_config(admin_user["id"])
        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        questions = await question_service.reorder_questions(
            bot_id=bot["id"],
            admin_user_id=admin_user["id"],
            question_orders=reorder_data.question_orders
        )

        logger.info(f"Questions reordered by admin {admin_user['id']}")

        return {
            "message": "Questions reordered successfully",
            "questions": questions
        }

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reordering questions: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error reordering questions: {str(e)}"
        )


# === Responses Endpoints ===

@router.get("/responses")
async def get_responses(
    skip: int = 0,
    limit: int = 100,
    admin_user: dict = Depends(get_current_active_pro_or_admin)
):
    """
    Get user responses.

    Admin only.

    Args:
        skip: Number of records to skip (pagination)
        limit: Maximum number of records to return (max 1000)

    Returns:
        List of responses
    """
    try:
        if limit > 1000:
            limit = 1000

        bot = await bot_service.get_bot_config(admin_user["id"])
        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        responses = await response_service.get_responses_by_bot(
            bot_id=bot["id"],
            skip=skip,
            limit=limit
        )

        return {
            "responses": responses,
            "count": len(responses),
            "skip": skip,
            "limit": limit
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting responses: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting responses: {str(e)}"
        )


@router.get("/responses/stats")
async def get_stats(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Get response statistics.

    Admin only.

    Returns:
        Statistics with total count, completion rate, etc.
    """
    try:
        bot = await bot_service.get_bot_config(admin_user["id"])
        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        stats = await response_service.get_response_stats(bot["id"])

        return stats

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting response stats: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting response stats: {str(e)}"
        )


@router.get("/responses/export")
async def export_responses(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Export responses as CSV file.

    Admin only.

    Returns:
        CSV file with all responses
    """
    try:
        bot = await bot_service.get_bot_config(admin_user["id"])
        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        csv_content = await response_service.export_responses_csv(bot["id"])

        if not csv_content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No responses to export"
            )

        # Return as downloadable CSV file
        return StreamingResponse(
            io.StringIO(csv_content),
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=bot_responses_{bot['id']}.csv"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting responses: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error exporting responses: {str(e)}"
        )


@router.delete("/responses")
async def delete_all_responses(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Delete all responses for bot.

    Admin only. Use with caution - this cannot be undone.

    Returns:
        Number of deleted responses
    """
    try:
        bot = await bot_service.get_bot_config(admin_user["id"])
        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        count = await response_service.delete_all_responses(bot["id"])

        logger.warning(f"All responses deleted by admin {admin_user['id']}: {count} responses")

        return {
            "message": f"Deleted {count} responses",
            "count": count
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting responses: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting responses: {str(e)}"
        )


@router.get("/responses/distribution")
async def get_answer_distribution(admin_user: dict = Depends(get_current_active_pro_or_admin)):
    """
    Get answer distribution for each question.

    Admin only.

    Returns:
        Statistics with answer distribution for each question
    """
    try:
        bot = await bot_service.get_bot_config(admin_user["id"])
        if not bot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No bot configured"
            )

        distribution = await response_service.get_answer_distribution(bot["id"])

        return distribution

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting answer distribution: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error getting answer distribution: {str(e)}"
        )
