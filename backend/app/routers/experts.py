"""Experts management router."""
import json
import logging
import sys
from pathlib import Path
from typing import List
from fastapi import APIRouter, HTTPException, status, Depends

# Handle imports - support both direct import and package import
try:
    from backend.app.models.expert import ExpertCreate, ExpertUpdate, ExpertResponse
    from backend.app.services.expert_service import (
        create_expert,
        get_expert,
        list_experts,
        update_expert,
        delete_expert,
        update_expert_telegram_posts,
    )
    from backend.app.core.dependencies import get_current_user
except ImportError:
    # Fallback for direct file import
    backend_path = Path(__file__).parent.parent.parent
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    from app.models.expert import ExpertCreate, ExpertUpdate, ExpertResponse
    from app.services.expert_service import (
        create_expert,
        get_expert,
        list_experts,
        update_expert,
        delete_expert,
        update_expert_telegram_posts,
    )
    from app.core.dependencies import get_current_user

router = APIRouter(tags=["Experts"])

logger = logging.getLogger(__name__)

# Try to import LLMService - if it fails, the analyze endpoint will be disabled
try:
    from backend.app.services.llm_service import LLMService, get_user_api_key
    LLM_SERVICE_AVAILABLE = True
    logger.info("LLMService module loaded successfully")
except ImportError as e:
    logger.warning(f"LLMService not available: {e}. Analyze endpoint will be disabled.")
    LLM_SERVICE_AVAILABLE = False
    LLMService = None
    get_user_api_key = None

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
        logger.error(f"Error getting experts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve experts: {str(e)}"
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
        logger.error(f"Error getting expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve expert: {str(e)}"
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
        logger.error(f"Error creating expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create expert: {str(e)}"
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
        logger.error(f"Error updating expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update expert: {str(e)}"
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
        logger.error(f"Error deleting expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete expert: {str(e)}"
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

        # Parse Telegram channel (last month)
        try:
            posts = await parse_telegram_channel(telegram_url, days=30, max_posts=500)
        except ValueError as e:
            # Handle validation errors (invalid URL, channel not found, etc.)
            logger.error(f"Error parsing Telegram channel: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )
        except Exception as e:
            # Handle other errors (API issues, connection problems, etc.)
            logger.error(f"Telegram API error: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Failed to parse Telegram channel: {str(e)}"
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
        logger.error(f"Error parsing expert Telegram: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse Telegram posts: {str(e)}"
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
            logger.error(f"Error parsing telegram_posts JSON: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to parse stored posts: {str(e)}"
            )
        
        return {
            "expert_id": expert_id,
            "posts": posts,
            "posts_count": len(posts) if isinstance(posts, list) else 0
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting expert Telegram posts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get Telegram posts: {str(e)}"
        )


@router.post("/experts/{expert_id}/analyze")
async def analyze_expert(expert_id: str, current_user: dict = Depends(get_current_user)):
    """
    Analyze expert's posts using LLM to get general information, training info, offer points, and offer insights.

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
    if not LLM_SERVICE_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM service is not available. Please configure POLZA_AI_API_KEY environment variable."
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
            logger.error(f"Error parsing telegram_posts JSON: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to parse stored posts: {str(e)}"
            )
        
        if not posts or len(posts) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No posts found. Please parse Telegram posts first."
            )
        
        # Combine post texts, limit to last 20 posts or 10000 characters
        post_texts = []
        total_length = 0
        max_length = 10000
        
        # Take last 20 posts or until we reach max_length
        for post in reversed(posts[-20:]):
            post_text = post.get("text", "")
            if post_text:
                if total_length + len(post_text) > max_length:
                    remaining = max_length - total_length
                    if remaining > 100:  # Only add if we have meaningful space
                        post_texts.append(post_text[:remaining])
                    break
                post_texts.append(post_text)
                total_length += len(post_text)
        
        if not post_texts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No valid post texts found for analysis."
            )
        
        posts_text = "\n\n---\n\n".join(post_texts)
        
        # Check if user has API key configured
        user_api_key = await get_user_api_key(current_user["id"])
        if not user_api_key:
            raise HTTPException(
                status_code=403,
                detail="API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ."
            )
        
        # Create LLM service instance
        llm_service = LLMService()
        llm_service.set_api_key(user_api_key)  # Use user's API key
        
        # System prompt
        system_prompt = """Ты - аналитик, который анализирует посты эксперта в Telegram. 
Твоя задача - дать четкие и структурированные ответы на вопросы.
Отвечай на русском языке, кратко и по делу."""
        
        # User prompt
        user_prompt = f"""Проанализируй следующие посты эксперта и ответь на 4 вопроса:

{posts_text}

Вопросы:
1. Общая информация: чем занимается этот эксперт? Опиши его деятельность, нишу, специализацию.
2. Обучение: есть ли у эксперта обучение, курсы, программы? Если да, опиши их. Если нет, напиши "Обучение не найдено".
3. Оффер: за что можно похвалить этого эксперта при составлении оффера? Перечисли его достижения, сильные стороны, уникальные предложения.
4. Что будет полезно знать при создании оффера: какие особенности эксперта, его стиль общения, подходы, ценности, боли аудитории или другие важные детали стоит учесть при создании оффера для этого эксперта?

Ответь в формате:
1. Общая информация: [ответ]
2. Обучение: [ответ]
3. Оффер: [ответ]
4. Что будет полезно знать при создании оффера: [ответ]"""
        
        # Call LLM
        logger.info(f"Analyzing expert {expert_id} with {len(post_texts)} posts")
        try:
            analysis_text = await llm_service.generate_text(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=2000
            )
        except Exception as e:
            logger.error(f"Error calling LLM service: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Failed to analyze posts: {str(e)}"
            )
        
        # Parse response
        general_info = ""
        training = ""
        offer = ""
        offer_insights = ""
        
        # Try to parse structured response
        lines = analysis_text.split('\n')
        current_section = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Check for section headers
            if line.startswith('1.') or 'Общая информация' in line:
                current_section = 'general'
                # Extract text after colon
                if ':' in line:
                    general_info = line.split(':', 1)[1].strip()
                continue
            elif line.startswith('2.') or 'Обучение' in line:
                current_section = 'training'
                if ':' in line:
                    training = line.split(':', 1)[1].strip()
                continue
            elif line.startswith('3.') or ('Оффер' in line and 'полезно знать' not in line):
                current_section = 'offer'
                if ':' in line:
                    offer = line.split(':', 1)[1].strip()
                continue
            elif line.startswith('4.') or 'Что будет полезно знать при создании оффера' in line or 'полезно знать при создании оффера' in line:
                current_section = 'offer_insights'
                if ':' in line:
                    offer_insights = line.split(':', 1)[1].strip()
                continue
            
            # Add line to current section
            if current_section == 'general':
                if general_info:
                    general_info += ' ' + line
                else:
                    general_info = line
            elif current_section == 'training':
                if training:
                    training += ' ' + line
                else:
                    training = line
            elif current_section == 'offer':
                if offer:
                    offer += ' ' + line
                else:
                    offer = line
            elif current_section == 'offer_insights':
                if offer_insights:
                    offer_insights += ' ' + line
                else:
                    offer_insights = line
        
        # If parsing failed, return raw text
        if not general_info and not training and not offer and not offer_insights:
            logger.warning("Failed to parse LLM response, returning raw text")
            # Try to split by numbers
            parts = analysis_text.split('\n\n')
            if len(parts) >= 4:
                general_info = parts[0].strip()
                training = parts[1].strip()
                offer = parts[2].strip()
                offer_insights = parts[3].strip()
            elif len(parts) >= 3:
                general_info = parts[0].strip()
                training = parts[1].strip()
                offer = parts[2].strip()
            else:
                general_info = analysis_text
        
        return {
            "expert_id": expert_id,
            "general_info": general_info or "Информация не найдена",
            "training": training or "Информация не найдена",
            "offer": offer or "Информация не найдена",
            "offer_insights": offer_insights or "Информация не найдена"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error analyzing expert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to analyze expert: {str(e)}"
        )


@router.post("/experts/{expert_id}/generate-offer")
async def generate_offer(expert_id: str, request_data: dict, current_user: dict = Depends(get_current_user)):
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
    if not LLM_SERVICE_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM service is not available. Please configure POLZA_AI_API_KEY environment variable."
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
        
        # Check if user has API key configured
        user_api_key = await get_user_api_key(current_user["id"])
        if not user_api_key:
            raise HTTPException(
                status_code=403,
                detail="API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ."
            )
        
        # Create LLM service instance
        llm_service = LLMService()
        llm_service.set_api_key(user_api_key)  # Use user's API key
        
        # System prompt
        # System prompt - используем кастомный промпт из запроса, если есть
        default_system_prompt = """Ты - копирайтер для Telegram. Твоя задача - написать оффер (предложение о сотрудничестве) эксперту от продюсера/агента.
Оффер должен быть:
- Убедительным и цепляющим
- Показывать ценность и выгоды сотрудничества для эксперта
- Подчеркивать, что продюсер/агент может помочь эксперту в развитии
- Использовать Telegram форматирование: *жирный* для ключевых слов, эмодзи (2-3 на оффер)
- Длиной до 1024 символов
- Состоять из 2-3 абзацев: заголовок с предложением, описание выгод, призыв к действию

Пиши на русском языке. Помни: ты пишешь оффер ЭКСПЕРТУ с предложением работы/сотрудничества."""
        
        system_prompt = custom_system_prompt if custom_system_prompt else default_system_prompt
        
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
            
            if expert_analysis.get("general_info"):
                analysis_sections.append(f"Общая информация об эксперте:\n{expert_analysis['general_info']}")
            
            if expert_analysis.get("training"):
                analysis_sections.append(f"Обучение и программы эксперта:\n{expert_analysis['training']}")
            
            if expert_analysis.get("offer"):
                analysis_sections.append(f"Сильные стороны и достижения эксперта:\n{expert_analysis['offer']}")
            
            if expert_analysis.get("offer_insights"):
                analysis_sections.append(f"Важная информация для создания оффера:\n{expert_analysis['offer_insights']}")
            
            if analysis_sections:
                analysis_section = f"\n\n--- АНАЛИЗ ЭКСПЕРТА ---\n\n"
                analysis_section += "\n\n---\n\n".join(analysis_sections)
                analysis_section += "\n\n--- КОНЕЦ АНАЛИЗА ---\n"
        
        # Формируем контекст постов
        posts_context_section = ""
        if posts_context:
            posts_context_section = f"\n\nПримеры постов эксперта (для понимания его стиля и подхода):\n{posts_context}"
        
        # Используем кастомный пользовательский промпт, если есть, иначе стандартный
        if custom_user_prompt:
            # Подставляем переменные в кастомный промпт
            user_prompt = custom_user_prompt.replace("{topic}", topic)
            user_prompt = user_prompt.replace("{expert_info}", expert_info)
            user_prompt = user_prompt.replace("{analysis_section}", analysis_section)
            user_prompt = user_prompt.replace("{posts_context}", posts_context_section)
        else:
            # Стандартный промпт
            user_prompt = f"""Напиши оффер следующему эксперту с предложением сотрудничества на тему: "{topic}"

{expert_info}"""
            
            if analysis_section:
                user_prompt += analysis_section
            
            if posts_context_section:
                user_prompt += posts_context_section
            
            user_prompt += """

Напиши оффер от продюсера/агента эксперту, который покажет выгоды сотрудничества и заинтересует эксперта. Используй информацию из анализа эксперта, чтобы сделать оффер более персонализированным и релевантным. Оффер должен быть обращен к эксперту (используй "ты", "вас" и т.д.)."""
        
        # Call LLM
        logger.info(f"Generating offer for expert {expert_id} on topic: {topic}")
        try:
            offer_text = await llm_service.generate_text(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=0.8,
                max_tokens=1500
            )
        except Exception as e:
            logger.error(f"Error calling LLM service: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Failed to generate offer: {str(e)}"
            )
        
        # Clean up the response (remove any extra formatting)
        offer_text = offer_text.strip()
        
        return {
            "expert_id": expert_id,
            "offer": offer_text
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate offer: {str(e)}"
        )
