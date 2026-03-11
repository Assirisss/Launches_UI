"""Experts management router."""
import json
import logging
import os
import sys
from pathlib import Path
from typing import List
from fastapi import APIRouter, HTTPException, status, Depends
import httpx

# Handle imports - support both direct import and package import
try:
    from backend.app.models.expert import ExpertCreate, ExpertUpdate, ExpertResponse, ExpertSummaryResponse, OfferSaveRequest
    from backend.app.services.expert_service import (
        create_expert,
        get_expert,
        list_experts,
        list_experts_summary,
        update_expert,
        delete_expert,
        update_expert_telegram_posts,
        update_expert_analysis,
        update_expert_offer,
    )
    from backend.app.core.dependencies import get_current_user, make_quota_dependency
    from backend.app.services.system_prompts_service import get_system_prompt
except ImportError:
    # Fallback for direct file import
    backend_path = Path(__file__).parent.parent.parent
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    from app.models.expert import ExpertCreate, ExpertUpdate, ExpertResponse, ExpertSummaryResponse, OfferSaveRequest
    from app.services.expert_service import (
        create_expert,
        get_expert,
        list_experts,
        list_experts_summary,
        update_expert,
        delete_expert,
        update_expert_telegram_posts,
        update_expert_analysis,
        update_expert_offer,
    )
    from app.core.dependencies import get_current_user, make_quota_dependency
    from app.services.system_prompts_service import get_system_prompt

router = APIRouter(tags=["Experts"])

logger = logging.getLogger(__name__)

# OpenRouter API configuration
OPENROUTER_API_URL = os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1")

# Try to import LLMService - if it fails, the analyze endpoint will be disabled
try:
    from backend.app.services.llm_service import LLMService
    LLM_SERVICE_AVAILABLE = True
    logger.info("LLMService module loaded successfully")
except ImportError as e:
    logger.warning(f"LLMService not available: {e}. Analyze endpoint will be disabled.")
    LLM_SERVICE_AVAILABLE = False
    LLMService = None

# Try to import telegram parser - if it fails, the parse endpoint will be disabled
try:
    try:
        from backend.app.services.telegram_parser import (
            parse_telegram_channel,
            TELETHON_AVAILABLE as TELEGRAM_TELETHON_AVAILABLE
        )
    except ImportError:
        from app.services.telegram_parser import (
            parse_telegram_channel,
            TELETHON_AVAILABLE as TELEGRAM_TELETHON_AVAILABLE
        )
    TELEGRAM_PARSER_AVAILABLE = True
    logger.info(f"Telegram parser module loaded. Telethon available: {TELEGRAM_TELETHON_AVAILABLE}")
except ImportError as e:
    logger.warning(f"Telegram parser not available: {e}. Parse endpoint will be disabled.")
    TELEGRAM_PARSER_AVAILABLE = False
    TELEGRAM_TELETHON_AVAILABLE = False
    parse_telegram_channel = None


@router.get("/experts", response_model=List[ExpertResponse])
async def get_experts(current_user: dict = Depends(get_current_user)):
    """Get list of all experts for the current user."""
    try:
        experts = await list_experts(current_user["id"])
        return experts
    except Exception as e:
        logger.error(f"Error getting experts: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve experts"
        )


@router.get("/experts/summary", response_model=List[ExpertSummaryResponse])
async def get_experts_summary(current_user: dict = Depends(get_current_user)):
    """Get lightweight list of all experts (excludes telegram_posts, analysis_*, last_offer_*)."""
    try:
        experts = await list_experts_summary(current_user["id"])
        return experts
    except Exception as e:
        logger.error(f"Error getting experts summary: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve experts"
        )


@router.get("/experts/{expert_id}", response_model=ExpertResponse)
async def get_expert_by_id(expert_id: str, current_user: dict = Depends(get_current_user)):
    """Get an expert by ID for the current user."""
    try:
        expert = await get_expert(expert_id, current_user["id"])
        if not expert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )
        return expert
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting expert: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve expert"
        )


@router.post("/experts", response_model=ExpertResponse, status_code=status.HTTP_201_CREATED)
async def create_new_expert(expert_data: ExpertCreate, current_user: dict = Depends(get_current_user)):
    """Create a new expert for the current user."""
    try:
        expert = await create_expert(
            name=expert_data.name,
            user_id=current_user["id"],
            description=expert_data.description,
            telegram=expert_data.telegram,
            youtube=expert_data.youtube,
            niche=expert_data.niche,
            priority=expert_data.priority
        )
        return expert
    except Exception as e:
        logger.error(f"Error creating expert: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create expert"
        )


@router.put("/experts/{expert_id}", response_model=ExpertResponse)
async def update_expert_by_id(expert_id: str, expert_data: ExpertUpdate, current_user: dict = Depends(get_current_user)):
    """Update an expert for the current user."""
    try:
        # Check if expert exists
        existing = await get_expert(expert_id, current_user["id"])
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )

        expert = await update_expert(
            expert_id=expert_id,
            user_id=current_user["id"],
            name=expert_data.name,
            description=expert_data.description,
            telegram=expert_data.telegram,
            youtube=expert_data.youtube,
            niche=expert_data.niche,
            priority=expert_data.priority
        )
        return expert
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating expert: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update expert"
        )


@router.delete("/experts/{expert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expert_by_id(expert_id: str, current_user: dict = Depends(get_current_user)):
    """Delete an expert for the current user."""
    try:
        deleted = await delete_expert(expert_id, current_user["id"])
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting expert: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete expert"
        )


@router.post("/experts/{expert_id}/parse-telegram")
async def parse_expert_telegram(expert_id: str, current_user: dict = Depends(get_current_user)):
    """
    Parse Telegram posts from expert's channel for the last month.
    
    Args:
        expert_id: Expert ID
    
    Returns:
        Dictionary with parsing results:
        {
            "expert_id": "...",
            "posts_count": 10,
            "message": "Successfully parsed 10 posts from Telegram channel"
        }
    """
    if not TELEGRAM_PARSER_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram parser is not available. Please install telethon and configure TELEGRAM_API_ID and TELEGRAM_API_HASH."
        )
    
    # Check if telethon is actually available inside the module
    logger.info(f"Checking telethon availability: TELEGRAM_PARSER_AVAILABLE={TELEGRAM_PARSER_AVAILABLE}, TELEGRAM_TELETHON_AVAILABLE={TELEGRAM_TELETHON_AVAILABLE}")
    if not TELEGRAM_TELETHON_AVAILABLE:
        logger.error("Telethon is not available in the telegram_parser module")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telethon library is not installed or not available. Please install it with: poetry add telethon (or pip install telethon) and restart the server."
        )
    
    try:
        # Check if expert exists
        expert = await get_expert(expert_id, current_user["id"])
        if not expert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )

        # Check if expert has telegram field
        if not expert.get("telegram"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Expert {expert_id} does not have a Telegram channel specified"
            )

        telegram_url = expert["telegram"]
        logger.info(f"Parsing Telegram channel for expert {expert_id}: {telegram_url}")

        # Check if user has authorized Telegram session
        try:
            from backend.app.services.telegram_parser import get_telegram_client
            client = await get_telegram_client(current_user["id"])

            # Connect and check authorization
            if not client.is_connected():
                await client.connect()

            if not await client.is_user_authorized():
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Telegram session not authorized. Please authorize in Settings first."
                )

            logger.info(f"Telegram session verified for user {current_user['id']}")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error checking Telegram authorization: {e}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Telegram session not authorized or invalid. Please authorize in Settings first."
            )

        # Parse Telegram channel (last 6 months)
        try:
            posts = await parse_telegram_channel(
                telegram_url,
                user_id=current_user["id"],
                days=180,
                max_posts=1000
            )
        except ValueError as e:
            # Handle validation errors (invalid URL, channel not found, etc.)
            logger.error(f"Error parsing Telegram channel: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )
        except Exception as e:
            # Handle other errors (API issues, connection problems, etc.)
            logger.error(f"Telegram API error: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to parse Telegram channel"
            )

        # Save posts to database
        if posts:
            await update_expert_telegram_posts(expert_id, current_user["id"], posts)
            logger.info(f"Saved {len(posts)} posts for expert {expert_id}")
            return {
                "expert_id": expert_id,
                "posts_count": len(posts),
                "message": f"Successfully parsed {len(posts)} posts from Telegram channel"
            }
        else:
            # No posts found, but still return success
            logger.info(f"No posts found for expert {expert_id} in the last month")
            return {
                "expert_id": expert_id,
                "posts_count": 0,
                "message": "No posts found in the last month"
            }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error parsing expert Telegram: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to parse Telegram posts"
        )


@router.get("/experts/{expert_id}/telegram-posts")
async def get_expert_telegram_posts(expert_id: str, current_user: dict = Depends(get_current_user)):
    """
    Get parsed Telegram posts for an expert.

    Args:
        expert_id: Expert ID

    Returns:
        Dictionary with posts data:
        {
            "expert_id": "...",
            "posts": [...],
            "posts_count": 10
        }
    """
    try:
        # Check if expert exists
        expert = await get_expert(expert_id, current_user["id"])
        if not expert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )
        
        # Get telegram_posts from expert
        telegram_posts_json = expert.get("telegram_posts")
        
        if not telegram_posts_json:
            return {
                "expert_id": expert_id,
                "posts": [],
                "posts_count": 0,
                "message": "No posts parsed yet"
            }
        
        # Parse JSON string to list
        try:
            posts = json.loads(telegram_posts_json)
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing telegram_posts JSON: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to parse stored posts"
            )

        return {
            "expert_id": expert_id,
            "posts": posts,
            "posts_count": len(posts) if isinstance(posts, list) else 0
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting expert Telegram posts: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get Telegram posts"
        )


@router.post("/experts/{expert_id}/analyze")
async def analyze_expert(expert_id: str, current_user: dict = Depends(make_quota_dependency("llm", "experts/analyze"))):
    """
    Analyze expert's posts using OpenRouter API to get general information, training info, offer points, and offer insights.

    Args:
        expert_id: Expert ID

    Returns:
        Dictionary with analysis results:
        {
            "expert_id": "...",
            "general_info": "...",
            "training": "...",
            "offer": "...",
            "offer_insights": "..."
        }
    """
    if not os.getenv("OPENROUTER_API_KEY", ""):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenRouter API ключ не настроен. Пожалуйста, настройте OPENROUTER_API_KEY в переменных окружения."
        )

    try:
        # Check if expert exists
        expert = await get_expert(expert_id, current_user["id"])
        if not expert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )
        
        # Get telegram_posts from expert
        telegram_posts_json = expert.get("telegram_posts")
        
        if not telegram_posts_json:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No posts found. Please parse Telegram posts first."
            )
        
        # Parse JSON string to list
        try:
            posts = json.loads(telegram_posts_json)
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing telegram_posts JSON: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to parse stored posts"
            )

        if not posts or len(posts) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No posts found. Please parse Telegram posts first."
            )
        
        # Smart filtering: filter posts by text length and engagement
        min_text_length = 150
        max_posts_for_analysis = 50
        max_total_length = 25000

        # Step 1: Filter posts with text >= 150 characters
        filtered_posts = []
        for post in posts:
            post_text = post.get("text", "")
            if post_text and len(post_text) >= min_text_length:
                # Calculate engagement metric: views * (reactions / views)
                views = post.get("views", 0)
                reactions = post.get("reactions", [])
                total_reactions = sum(r.get("count", 0) for r in reactions) if reactions else 0

                # Engagement score: weighted combination of views and reaction rate
                if views > 0:
                    reaction_rate = total_reactions / views
                    engagement_score = views * (1 + reaction_rate * 10)  # Boost posts with high reaction rate
                else:
                    engagement_score = 0

                filtered_posts.append({
                    "text": post_text,
                    "engagement_score": engagement_score,
                    "views": views,
                    "reactions": total_reactions
                })

        if not filtered_posts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No posts with sufficient text length found. Try parsing more posts or adjust the filter."
            )

        # Step 2: Sort by engagement score (descending)
        filtered_posts.sort(key=lambda x: x["engagement_score"], reverse=True)

        # Step 3: Take top N posts
        top_posts = filtered_posts[:max_posts_for_analysis]

        # Step 4: Combine post texts, respecting max_total_length
        post_texts = []
        total_length = 0

        for post in top_posts:
            post_text = post["text"]
            if total_length + len(post_text) > max_total_length:
                remaining = max_total_length - total_length
                if remaining > 200:  # Only add if we have meaningful space
                    post_texts.append(post_text[:remaining])
                break
            post_texts.append(post_text)
            total_length += len(post_text)

        if not post_texts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No valid post texts found for analysis after filtering."
            )

        posts_text = "\n\n---\n\n".join(post_texts)

        # Log filtering stats
        logger.info(
            f"Filtered {len(filtered_posts)} posts from {len(posts)} total. "
            f"Using top {len(post_texts)} posts for analysis (total length: {total_length} chars)"
        )
        
        # System prompt
        system_prompt = """Ты — аналитик экспертов, который анализирует их Telegram-посты для составления коммерческого профиля.

Твоя задача:
1. На основе постов эксперта ответить на 5 структурированных вопросов.
2. Отвечать ЧЁТКО И КРАТКО, без воды и общих фраз. Каждый ответ должен быть 3-5 предложений максимум.
3. Если информации по какому-то вопросу нет в постах — напиши "Информация не найдена", но не придумывай.
4. Выделяй только ключевые факты, цифры, конкретные формулировки из постов эксперта.
5. Если эксперт упоминает кейсы, достижения, цифры — кратко упомяни их (1-2 примера достаточно).
6. Анализируй не только явный контент (что эксперт пишет), но и стиль подачи, tone of voice, ценности, которые транслирует.

ВАЖНО: Отвечай кратко и по делу. Избегай развёрнутых объяснений. Цель — получить сжатую, структурированную информацию.

Формат ответа — строго по структуре

Язык ответа: русский."""
        
        # User prompt
        user_prompt = f"""Проанализируй следующие посты эксперта и ответь на 5 вопросов:

{posts_text}

Вопросы:

1. Профиль эксперта: кто он и чем занимается?
   - Основная деятельность и специализация
   - Ниша и сегмент рынка
   - Целевая аудитория (кто его клиенты, их боли и запросы)
   - Форматы работы (консультации, курсы, услуги, инфопродукты)


2. Продуктовая линейка: что продаёт эксперт?
   - Какие продукты/услуги есть сейчас? (курсы, консультации, программы, инфопродукты)
   - Есть ли флагманский/основной продукт?
   - Ценовой сегмент (если упоминается)
   - Пробелы: чего нет в линейке, но могло бы быть востребовано?

3. Сильные стороны: за что его ценят?
   - Достижения и результаты: кейсы, цифры, конкретные успехи клиентов
   - Социальное доказательство: отзывы, упоминания в медиа, награды
   - Уникальность: чем отличается от конкурентов? (метод, подход, опыт)
   - Авторитет: публикации, выступления, экспертный статус

4. Стиль и ценности: как общается и что транслирует?
   - Tone of voice: формальный/неформальный, строгий/дружелюбный, мотивирующий/информативный
   - Ключевые ценности эксперта (что он транслирует: результат, системность, экологичность, свобода и т.д.)
   - Боли и запросы его аудитории (что их беспокоит, какие проблемы решают через эксперта)
   - Особенности подачи: использует ли сторителлинг, кейсы, научный подход, юмор, метафоры

5. Контекст для оффера: что критично учесть?
   - Текущая загруженность и планы: что сейчас в приоритете у эксперта?
   - Опыт сотрудничества: есть ли упоминания о работе с продюсерами/агентствами?
   - Запросы на развитие: что эксперт хочет развивать или масштабировать?
   - Ограничения: что НЕ подойдёт этому эксперту в оффере?

---

Ответь строго в формате (каждый ответ - 3-5 предложений, кратко и по делу):

1. Профиль эксперта:
[Краткий ответ: специализация, ниша, целевая аудитория, форматы работы]

2. Продуктовая линейка:
[Краткий ответ: основные продукты, флагман, ценовой сегмент, пробелы]

3. Сильные стороны:
[Краткий ответ: ключевые достижения/кейсы, уникальность, авторитет]

4. Стиль и ценности:
[Краткий ответ: tone of voice, ключевые ценности, боли аудитории, стиль подачи]

5. Контекст для оффера:
[Краткий ответ: текущие планы, опыт сотрудничества, запросы на развитие, ограничения]"""
        
        # Call OpenRouter API
        logger.info(f"Analyzing expert {expert_id} with {len(post_texts)} posts using OpenRouter API")
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{OPENROUTER_API_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {os.getenv("OPENROUTER_API_KEY", "")}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "deepseek/deepseek-chat",
                        "messages": [
                            {
                                "role": "system",
                                "content": system_prompt
                            },
                            {
                                "role": "user",
                                "content": user_prompt
                            }
                        ],
                        "max_tokens": 2000,
                        "temperature": 0.7
                    }
                )

                if response.status_code != 200:
                    logger.error(f"OpenRouter API error: {response.status_code} - {response.text}")
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail=f"Ошибка OpenRouter API: {response.status_code}"
                    )

                result_data = response.json()
                analysis_text = result_data["choices"][0]["message"]["content"]

                if not analysis_text or not analysis_text.strip():
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Пустой ответ от OpenRouter API"
                    )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error calling OpenRouter API: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to analyze posts"
            )

        # Parse response
        profile = ""
        products = ""
        strengths = ""
        style = ""
        context = ""

        # Try to parse structured response
        lines = analysis_text.split('\n')
        current_section = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Check for section headers
            if line.startswith('1.') or 'Профиль эксперта' in line:
                current_section = 'profile'
                # Extract text after colon
                if ':' in line:
                    profile = line.split(':', 1)[1].strip()
                continue
            elif line.startswith('2.') or 'Продуктовая линейка' in line:
                current_section = 'products'
                if ':' in line:
                    products = line.split(':', 1)[1].strip()
                continue
            elif line.startswith('3.') or 'Сильные стороны' in line:
                current_section = 'strengths'
                if ':' in line:
                    strengths = line.split(':', 1)[1].strip()
                continue
            elif line.startswith('4.') or 'Стиль и ценности' in line:
                current_section = 'style'
                if ':' in line:
                    style = line.split(':', 1)[1].strip()
                continue
            elif line.startswith('5.') or 'Контекст для оффера' in line:
                current_section = 'context'
                if ':' in line:
                    context = line.split(':', 1)[1].strip()
                continue

            # Add line to current section
            if current_section == 'profile':
                if profile:
                    profile += ' ' + line
                else:
                    profile = line
            elif current_section == 'products':
                if products:
                    products += ' ' + line
                else:
                    products = line
            elif current_section == 'strengths':
                if strengths:
                    strengths += ' ' + line
                else:
                    strengths = line
            elif current_section == 'style':
                if style:
                    style += ' ' + line
                else:
                    style = line
            elif current_section == 'context':
                if context:
                    context += ' ' + line
                else:
                    context = line

        # If parsing failed, return raw text
        if not profile and not products and not strengths and not style and not context:
            logger.warning("Failed to parse LLM response, returning raw text")
            # Try to split by numbers
            parts = analysis_text.split('\n\n')
            if len(parts) >= 5:
                profile = parts[0].strip()
                products = parts[1].strip()
                strengths = parts[2].strip()
                style = parts[3].strip()
                context = parts[4].strip()
            elif len(parts) >= 4:
                profile = parts[0].strip()
                products = parts[1].strip()
                strengths = parts[2].strip()
                style = parts[3].strip()
            elif len(parts) >= 3:
                profile = parts[0].strip()
                products = parts[1].strip()
                strengths = parts[2].strip()
            else:
                profile = analysis_text

        # Prepare analysis data
        analysis_data = {
            "profile": profile or "Информация не найдена",
            "products": products or "Информация не найдена",
            "strengths": strengths or "Информация не найдена",
            "style": style or "Информация не найдена",
            "context": context or "Информация не найдена"
        }

        # Save analysis to database
        await update_expert_analysis(
            expert_id=expert_id,
            user_id=current_user["id"],
            analysis_data=analysis_data
        )

        return {
            "expert_id": expert_id,
            **analysis_data
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error analyzing expert: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to analyze expert"
        )


@router.post("/experts/{expert_id}/generate-offer")
async def generate_offer(expert_id: str, request_data: dict, current_user: dict = Depends(make_quota_dependency("llm", "experts/generate-offer"))):
    """
    Generate an offer text for an expert based on a topic.

    Args:
        expert_id: Expert ID
        request_data: OfferGenerateRequest with "topic" field

    Returns:
        Dictionary with generated offer:
        {
            "expert_id": "...",
            "offer": "..."
        }
    """
    if not os.getenv("OPENROUTER_API_KEY", ""):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenRouter API ключ не настроен. Пожалуйста, настройте OPENROUTER_API_KEY в переменных окружения."
        )

    try:
        topic = request_data.get("topic", "").strip()
        if not topic:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Topic is required"
            )

        # Получаем кастомный промпт из запроса, если есть
        custom_system_prompt = request_data.get("system_prompt")

        # Получаем пользовательский промпт из запроса, если есть
        custom_user_prompt = request_data.get("user_prompt")

        # Получаем данные анализа эксперта из запроса, если есть
        expert_analysis = request_data.get("expert_analysis")

        # Check if expert exists
        expert = await get_expert(expert_id, current_user["id"])
        if not expert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expert with id {expert_id} not found"
            )
        
        # Get expert information
        expert_name = expert.get("name", "Эксперт")
        expert_niche = expert.get("niche", "")
        expert_description = expert.get("description", "")
        
        # Get telegram_posts from expert if available
        telegram_posts_json = expert.get("telegram_posts")
        posts_context = ""
        
        if telegram_posts_json:
            try:
                posts = json.loads(telegram_posts_json)
                if posts and len(posts) > 0:
                    # Take last 10 posts for context
                    post_texts = []
                    total_length = 0
                    max_length = 5000
                    
                    for post in reversed(posts[-10:]):
                        post_text = post.get("text", "")
                        if post_text:
                            if total_length + len(post_text) > max_length:
                                remaining = max_length - total_length
                                if remaining > 100:
                                    post_texts.append(post_text[:remaining])
                                break
                            post_texts.append(post_text)
                            total_length += len(post_text)
                    
                    if post_texts:
                        posts_context = "\n\n---\n\n".join(post_texts)
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse telegram_posts for expert {expert_id}")
        
        # System prompt
        # System prompt - используем кастомный промпт из запроса, если есть
        default_system_prompt = """Ты — опытный продюсер образовательных продуктов, который создаёт персонализированные коммерческие предложения (офферы) для экспертов.

Твоя задача:
Создать убедительный, персонализированный оффер для эксперта о запуске совместного курса/образовательного продукта.

Принципы создания оффера:
1. ПЕРСОНАЛИЗАЦИЯ: используй конкретные факты об эксперте из анализа — его достижения, стиль, аудиторию, ценности. Покажи, что ты изучил его деятельность.
2. ЦЕННОСТНОЕ ПРЕДЛОЖЕНИЕ: не просто "давай запустим курс", а "вот как это решит твои задачи и усилит твои сильные стороны".
3. RESPECT: уважай экспертизу и время эксперта. Не пиши как новичку, пиши как равный партнёр.
4. КОНКРЕТИКА: избегай общих фраз типа "увеличим доход", "масштабируем бизнес". Привязывайся к реальным болям и запросам эксперта из анализа.
5. СТРУКТУРА ВЫГОД: покажи выгоды не только финансовые, но и репутационные, масштабные, временные.
6. СНЯТИЕ БАРЬЕРОВ: предвосхити возможные возражения (нет времени, уже есть продукты, сомнения в результате) и закрой их в тексте оффера.
7. ЛЁГКИЙ СЛЕДУЮЩИЙ ШАГ: предложи минимальное действие без обязательств (звонок, встреча, короткая презентация концепции).

Структура оффера (строго соблюдай):

**[Персональное обращение]** (2-3 предложения)
Обратись к эксперту по имени (если есть), покажи, что изучил его деятельность. Упомяни 1-2 конкретных факта о нём (достижение, подход, кейс).

**Почему именно это предложение:**
(1 абзац, 3-4 предложения)
Объясни, почему предлагаешь именно эту тему курса этому эксперту. Свяжи тему с его экспертизой, аудиторией, текущими задачами или пробелами в продуктовой линейке. Покажи инсайт.

**Что мы запустим:**
(1-2 абзаца)
Опиши концепцию продукта (курс, программа, интенсив). Формат, целевая аудитория продукта, ключевая ценность для учеников. Покажи, что это естественное продолжение текущей деятельности эксперта.

**Что это даст тебе:**
(Список 4-5 пунктов)
Перечисли конкретные выгоды для эксперта:
- Финансовые (если уместно, без конкретных цифр, если нет данных)
- Масштабирование охвата и влияния
- Укрепление позиционирования/авторитета
- Освобождение времени (если это актуально)
- Решение текущих задач эксперта (упомяни конкретные из анализа)

**Как мы будем работать:**
(1 абзац, 3-4 предложения)
Кратко опиши роль продюсера: что берёшь на себя ты (стратегия, маркетинг, запуск, техническая часть), что делает эксперт (контент, экспертиза). Сними нагрузку — покажи, что эксперту не нужно погружаться в операционку.

**Следующий шаг:**
(2-3 предложения)
Предложи лёгкое действие: звонок на 20-30 минут, встречу для обсуждения концепции, презентацию стратегии. Без давления, но с конкретикой (время, формат).

Тон и стиль:
- Профессиональный, но не формальный: пиши как равный партнёр, а не как проситель
- Уверенный, но не агрессивный: предлагай, а не навязывай
- Конкретный: используй факты из анализа, а не общие фразы
- Уважительный: признавай достижения эксперта, его опыт и ценность
- Без инфобиз-клише: избегай "пассивный доход", "автоворонки", "х10 к доходу" и подобного
- Эмпатичный: покажи понимание текущей ситуации и задач эксперта

ВАЖНО:
- НЕ используй факты и цифры, которых нет в анализе эксперта
- НЕ обещай конкретных финансовых результатов без данных
- НЕ пиши шаблонно — каждый оффер должен быть уникальным под конкретного эксперта
- НЕ перегружай текст — оффер должен быть до 2500 символов
- НЕ добавляй ничего после блока "Следующий шаг"

Длина оффера: 1500-2500 символов (включая пробелы)."""
        
        # 3-level prompt resolution: custom → system_prompts DB → hardcoded default
        if custom_system_prompt:
            system_prompt = custom_system_prompt
        else:
            db_sys_prompt = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('offer', group_id=group_id)
                if db_prompts and db_prompts.get("systemPrompt"):
                    db_sys_prompt = db_prompts["systemPrompt"]
            except Exception:
                pass
            system_prompt = db_sys_prompt if db_sys_prompt else default_system_prompt
        
        # Build context about expert
        expert_info = f"Эксперт: {expert_name}"
        if expert_niche:
            expert_info += f"\nНиша: {expert_niche}"
        if expert_description:
            expert_info += f"\nОписание: {expert_description}"
        
        # Строим секцию анализа эксперта
        analysis_section = ""
        if expert_analysis:
            analysis_sections = []

            if expert_analysis.get("profile"):
                analysis_sections.append(f"Профиль эксперта:\n{expert_analysis['profile']}")

            if expert_analysis.get("products"):
                analysis_sections.append(f"Продуктовая линейка:\n{expert_analysis['products']}")

            if expert_analysis.get("strengths"):
                analysis_sections.append(f"Сильные стороны:\n{expert_analysis['strengths']}")

            if expert_analysis.get("style"):
                analysis_sections.append(f"Стиль и ценности:\n{expert_analysis['style']}")

            if expert_analysis.get("context"):
                analysis_sections.append(f"Контекст для оффера:\n{expert_analysis['context']}")

            if analysis_sections:
                analysis_section = f"\n\n--- АНАЛИЗ ЭКСПЕРТА ---\n\n"
                analysis_section += "\n\n---\n\n".join(analysis_sections)
                analysis_section += "\n\n--- КОНЕЦ АНАЛИЗА ---\n"
        
        # Формируем контекст постов
        posts_context_section = ""
        if posts_context:
            posts_context_section = f"\n\nПримеры постов эксперта (для понимания его стиля и подхода):\n{posts_context}"
        
        # 3-level user prompt resolution: custom → system_prompts DB → hardcoded default
        if custom_user_prompt:
            # Подставляем переменные в кастомный промпт
            user_prompt = custom_user_prompt.replace("{topic}", topic)
            user_prompt = user_prompt.replace("{expert_info}", expert_info)
            user_prompt = user_prompt.replace("{analysis_section}", analysis_section)
            user_prompt = user_prompt.replace("{posts_context}", posts_context_section)
        else:
            # Try DB user prompt
            db_user_prompt = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('offer', group_id=group_id)
                if db_prompts and db_prompts.get("userPrompt"):
                    db_user_prompt = db_prompts["userPrompt"]
            except Exception:
                pass

            if db_user_prompt:
                user_prompt = db_user_prompt.replace("{topic}", topic)
                user_prompt = user_prompt.replace("{expert_info}", expert_info)
                user_prompt = user_prompt.replace("{analysis_section}", analysis_section)
                user_prompt = user_prompt.replace("{posts_context}", posts_context_section)
            else:
                # Стандартный промпт
                user_prompt = f"""Создай персонализированный оффер для эксперта о запуске совместного образовательного продукта.

Тема предложения:
{topic}

---

Анализ эксперта:

{analysis_section if analysis_section else "Анализ не предоставлен."}

---

Задача:
На основе темы предложения и полного анализа эксперта создай убедительный, персонализированный оффер.

Требования:
1. Используй конкретные факты из анализа (достижения, стиль, аудиторию, боли, текущие продукты)
2. Покажи, почему именно эта тема подходит этому эксперту
3. Объясни выгоды через призму его текущих задач и запросов
4. Соблюдай структуру из системного промпта
5. Длина: 1500-2500 символов

Не пиши ничего кроме текста оффера (без пояснений, заголовков "Оффер:", комментариев)."""
        
        # Call OpenRouter API
        logger.info(f"Generating offer for expert {expert_id} on topic: {topic} using OpenRouter API")
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{OPENROUTER_API_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {os.getenv("OPENROUTER_API_KEY", "")}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "deepseek/deepseek-chat",
                        "messages": [
                            {
                                "role": "system",
                                "content": system_prompt
                            },
                            {
                                "role": "user",
                                "content": user_prompt
                            }
                        ],
                        "max_tokens": 1500,
                        "temperature": 0.8
                    }
                )

                if response.status_code != 200:
                    logger.error(f"OpenRouter API error: {response.status_code} - {response.text}")
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail=f"Ошибка OpenRouter API: {response.status_code}"
                    )

                result_data = response.json()
                offer_text = result_data["choices"][0]["message"]["content"]

                if not offer_text or not offer_text.strip():
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Пустой ответ от OpenRouter API"
                    )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error calling OpenRouter API: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to generate offer"
            )

        # Clean up the response (remove any extra formatting)
        offer_text = offer_text.strip()

        # Save offer to database
        await update_expert_offer(
            expert_id=expert_id,
            user_id=current_user["id"],
            offer_text=offer_text,
            topic=topic
        )

        return {
            "expert_id": expert_id,
            "offer": offer_text
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating offer: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate offer"
        )


@router.post("/experts/{expert_id}/save-offer", response_model=dict)
async def save_manual_offer(
    expert_id: str,
    request: OfferSaveRequest,
    current_user: dict = Depends(get_current_user)
):
    """Сохранить ручной оффер для эксперта."""
    try:
        # Проверить существование эксперта
        expert = await get_expert(expert_id, current_user["id"])
        if not expert:
            raise HTTPException(status_code=404, detail="Expert not found")

        # Сохранить оффер
        await update_expert_offer(
            expert_id=expert_id,
            user_id=current_user["id"],
            offer_text=request.offer_text,
            topic=request.topic
        )

        return {"message": "Offer saved successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving manual offer: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save offer"
        )
