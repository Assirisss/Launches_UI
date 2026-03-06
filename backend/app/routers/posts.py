"""Posts generation router.

This router handles Telegram post generation:
- Generate posts using LightRAG knowledge graph + books library
- Regenerate posts based on feedback
"""
import asyncio
import logging
import os
from typing import Optional, List, Dict
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
import httpx

from backend.app.services import LLMService, EmbeddingService, QdrantService
from backend.app.core.dependencies import get_current_user, make_quota_dependency
from backend.app.services.brand_voice_service import get_brand_voice_by_id, format_brand_dna_for_prompt
from backend.app.services.system_prompts_service import get_system_prompt
from backend.app.services.post_generation_manager import post_generation_manager
from backend.app.models.post_generation import (
    PostGenerationStage,
    STAGE_NAMES,
    StartPostGenerationRequest,
    StartPostRegenerationRequest,
    StartTaskResponse,
    TaskStatusResponse,
    PostCancelled,
)

router = APIRouter(prefix="/posts", tags=["Posts"])
logger = logging.getLogger(__name__)

LIGHTRAG_URL = os.getenv("LIGHTRAG_URL", "http://lightrag:9621")

# Lazy service initialization
embedding_service = None
qdrant_service = None
llm_service = None


def get_embedding_service(api_key: str = None) -> EmbeddingService:
    """Get embedding service with optional API key"""
    if api_key:
        return EmbeddingService(api_key=api_key)
    global embedding_service
    if embedding_service is None:
        embedding_service = EmbeddingService()
    return embedding_service


def get_qdrant_service() -> QdrantService:
    """Get or create Qdrant service"""
    global qdrant_service
    if qdrant_service is None:
        qdrant_service = QdrantService()
    return qdrant_service


def get_llm_service() -> LLMService:
    """Get or create LLM service"""
    global llm_service
    if llm_service is None:
        llm_service = LLMService()
    return llm_service


# Models

class PostGenerateRequest(BaseModel):
    """Request model for post generation"""
    topic: str = Field(..., min_length=3, description="Post topic")
    meaning: Optional[str] = Field(None, description="Meaning/purpose to reveal in the post")
    model: Optional[str] = Field("gpt-5", description="Model key from UI dropdown")
    api_model: Optional[str] = Field(None, description="API model name (for custom models)")
    system_prompt: Optional[str] = Field(None, description="Custom system prompt")
    prompt_template: Optional[str] = Field(None, description="Custom prompt template with placeholders")
    use_books_library: Optional[bool] = Field(True, description="Whether to use books library for writing techniques")
    use_knowledge_graph: Optional[bool] = Field(True, description="Whether to use knowledge graph in LightRAG query")
    brand_voice_id: Optional[str] = Field(None, description="Brand Voice profile ID to apply style")


class PostGenerateResponse(BaseModel):
    """Response model for post generation"""
    post: str = Field(..., description="Generated post")
    logs: List[Dict[str, str]] = Field(default_factory=list, description="Process logs")


class PostRegenerateRequest(BaseModel):
    """Request model for post regeneration"""
    post: str = Field(..., min_length=1, description="Current post text to regenerate")
    feedback: str = Field(..., min_length=1, description="Feedback/requirements for regeneration")
    model: Optional[str] = Field("gpt-5", description="Model key from UI dropdown")
    api_model: Optional[str] = Field(None, description="API model name (for custom models)")
    system_prompt: Optional[str] = Field(None, description="Custom system prompt (fallback)")
    regenerate_prompt: Optional[str] = Field(None, description="Custom system prompt for regeneration")
    regenerate_template: Optional[str] = Field(None, description="Custom user prompt template for regeneration")
    brand_voice_id: Optional[str] = Field(None, description="Brand Voice profile ID to apply style")


# Endpoints

@router.post("/generate", response_model=PostGenerateResponse)
async def generate_post(request: PostGenerateRequest, current_user: dict = Depends(make_quota_dependency("llm", "posts/generate"))):
    """
    Generate a Telegram post based on topic using LightRAG and LLM

    Process:
    1. Search for expert information in LightRAG
    2. Generate post using LLM with retrieved context
    3. Format and limit to 1024 characters
    """
    logs = []

    def add_log(message: str, log_type: str = "info"):
        """Add log entry"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = {
            "timestamp": timestamp,
            "message": message,
            "type": log_type
        }
        logs.append(log_entry)
        logging.info(f"[{timestamp}] [{log_type.upper()}] {message}")

    try:
        # Check if API key is configured
        if not os.getenv("OPENROUTER_API_KEY", ""):
            raise HTTPException(
                status_code=500,
                detail="API ключ не настроен на сервере. Обратитесь к администратору."
            )

        # Начало генерации - логируем только тему
        add_log(f"Генерация поста для темы: '{request.topic}'", "info")

        # Step 1: Search for writing techniques in books library (if enabled)
        books_context_parts = []
        use_books = request.use_books_library if request.use_books_library is not None else True

        if use_books:
            # Запрос к Qdrant (библиотека книг)
            search_query = request.topic
            if request.meaning and request.meaning.strip():
                search_query = f"{request.topic}. {request.meaning}"
            add_log(f"Запрос к Qdrant: '{search_query}'", "info")
            
            try:
                embedding = get_embedding_service()
                qdrant = get_qdrant_service()

                # Check if collection exists
                collections = qdrant.get_collections()
                if "books_posts" not in collections:
                    if collections:
                        collection_name = collections[0]
                    else:
                        collection_name = None
                else:
                    collection_name = "books_posts"

                if collection_name:
                    # Generate embedding for query
                    query_embedding = await embedding.get_embedding(search_query)

                    if query_embedding:
                        # Search in books library
                        book_results = qdrant.search(
                            query_vector=query_embedding,
                            limit=5,
                            collection_name=collection_name,
                            user_id=current_user["id"]
                        )

                        if book_results:
                            # Информация от Qdrant
                            books_count = len(book_results)
                            books_text_preview = ""
                            for i, result in enumerate(book_results[:5], 1):
                                if result.text and result.text.strip():
                                    book_title = result.book_title or "Книга"
                                    books_context_parts.append(
                                        f"[Из книги '{book_title}']: {result.text.strip()}"
                                    )
                                    if i == 1:
                                        books_text_preview = result.text.strip()[:100] + "..."
                            
                            add_log(f"Qdrant: найдено {books_count} фрагментов. Пример: {books_text_preview}", "success")
                        else:
                            add_log("Qdrant: релевантных материалов не найдено", "info")
                    else:
                        add_log("Qdrant: ошибка создания вектора", "error")
                else:
                    add_log("Qdrant: коллекция не найдена", "error")
            except Exception as e:
                add_log(f"Qdrant: ошибка - {str(e)}", "error")
        else:
            add_log("Qdrant: отключен", "info")

        # Step 2: Search for information in LightRAG (only if enabled)
        use_graph = request.use_knowledge_graph if request.use_knowledge_graph is not None else True

        context_parts = []
        lightrag_context_parts = []  # Отдельный список для LightRAG контекста

        if use_graph:
            # Запрос к LightRAG
            add_log(f"Запрос к LightRAG: '{request.topic}'", "info")
            
            async with httpx.AsyncClient(timeout=60.0) as client:
                lightrag_query = {
                    "query": request.topic,
                    "mode": "mix",
                    "top_k": 15,
                    "chunk_top_k": 10,
                    "include_references": True,
                    "include_chunk_content": True,
                    "only_need_context": False,
                }
                
                try:
                    lightrag_response = await client.post(
                        f"{LIGHTRAG_URL}/query",
                        json=lightrag_query,
                        headers={"LIGHTRAG-WORKSPACE": str(current_user["id"])},
                        timeout=60.0
                    )
                    lightrag_response.raise_for_status()
                    lightrag_data = lightrag_response.json()

                    # Extract information from LightRAG response
                    response_text = lightrag_data.get("response", "")
                    references = lightrag_data.get("references", [])

                    # Add LightRAG information to separate list (PRIORITY - goes first)
                    lightrag_chunks_added = 0
                    
                    if response_text and response_text.strip():
                        lightrag_context_parts.append("=== ИНФОРМАЦИЯ ПО ТЕМЕ (LightRAG) ===")
                        lightrag_context_parts.append(f"Основная информация: {response_text}")
                        lightrag_chunks_added += 2

                    # Add chunk content from references
                    if references:
                        lightrag_context_parts.append("=== ДОПОЛНИТЕЛЬНАЯ ИНФОРМАЦИЯ ИЗ ДОКУМЕНТОВ (LightRAG) ===")
                        for ref in references[:10]:
                            content = ref.get("content", [])
                            file_path = ref.get("file_path", "неизвестный файл")
                            
                            if isinstance(content, list) and content:
                                for chunk in content[:4]:
                                    if isinstance(chunk, str) and chunk.strip():
                                        lightrag_context_parts.append(f"[Из документа '{file_path}']: {chunk.strip()}")
                                        lightrag_chunks_added += 1
                            elif isinstance(content, str) and content.strip():
                                lightrag_context_parts.append(f"[Из документа '{file_path}']: {content.strip()}")
                                lightrag_chunks_added += 1

                    # Информация от LightRAG
                    if lightrag_context_parts:
                        lightrag_total_chars = sum(len(part) for part in lightrag_context_parts)
                        response_preview = response_text[:150] + "..." if response_text and len(response_text) > 150 else (response_text or "нет")
                        add_log(f"LightRAG: {len(references)} источников, {lightrag_chunks_added} фрагментов, {lightrag_total_chars} символов. Ответ: {response_preview}", "success")
                    else:
                        add_log("LightRAG: информация не найдена", "warning")

                except httpx.ConnectError:
                    add_log("LightRAG: недоступен", "error")
                except Exception as e:
                    add_log(f"LightRAG: ошибка - {str(e)}", "error")
        else:
            add_log("LightRAG: отключен", "info")

        # Составление финального контекста
        lightrag_chars = sum(len(part) for part in lightrag_context_parts) if lightrag_context_parts else 0
        books_chars = sum(len(part) for part in books_context_parts) if books_context_parts else 0
        total_chars = lightrag_chars + books_chars
        
        # Собираем финальный контекст с приоритетом LightRAG
        final_parts = []
        
        # 1. Сначала добавляем ВЕСЬ LightRAG контекст (приоритет!)
        if lightrag_context_parts:
            final_parts.extend(lightrag_context_parts)
        
        # 2. Затем добавляем книги, но с умным ограничением если нужно
        if books_context_parts:
            final_parts.append("")
            final_parts.append("=== ТЕХНИКИ И ТЕОРИЯ НАПИСАНИЯ ПОСТОВ (Библиотека книг) ===")
            
            if total_chars > 3000:
                books_limit = max(800, 3000 - lightrag_chars - 200)
                books_text = "\n\n".join(books_context_parts)
                if len(books_text) > books_limit:
                    books_parts_limited = []
                    current_size = 0
                    for part in books_context_parts:
                        if current_size + len(part) <= books_limit:
                            books_parts_limited.append(part)
                            current_size += len(part)
                        else:
                            break
                    final_parts.extend(books_parts_limited)
                else:
                    final_parts.extend(books_context_parts)
            else:
                final_parts.extend(books_context_parts)
        
        context = "\n\n".join(final_parts)
        context_size = len(context)
        
        # Логируем составление контекста
        if context_size > 0:
            lightrag_percent = (lightrag_chars / context_size * 100) if context_size > 0 else 0
            books_percent = (books_chars / context_size * 100) if context_size > 0 else 0
            add_log(f"Составление контекста: {context_size} символов (LightRAG: {lightrag_percent:.0f}%, Книги: {books_percent:.0f}%)", "info")

        if not context or len(context.strip()) < 10:
            add_log("Предупреждение: не найдено достаточно информации", "error")
            context = f"Тема: {request.topic}"

        # Step 3: Generate post using LLM
        add_log("Генерация поста...", "info")

        llm = get_llm_service()

        llm_model = "deepseek/deepseek-chat"

        # 3-level prompt resolution: custom → system_prompts DB → hardcoded default
        if request.system_prompt and request.system_prompt.strip():
            system_prompt = request.system_prompt
        else:
            # Try to get from system_prompts DB (admin-configured)
            default_system_prompt = """Ты — автор сильных, цепляющих постов для Telegram-канала. Ты пишешь живым, понятным языком, без воды и канцелярита. Твой стиль — разговорный, но умный: ты раскрываешь мысль через примеры, мини-истории и понятные выводы.

Твоя задача:
1. На основе темы поста, основной идеи и дополнительного контекста написать цельный, логичный пост.
2. Пост должен быть полезным, конкретным и легко читаемым.
3. Текст должен быть ДО 1024 символов (включая пробелы и знаки препинания).
4. Стиль: живой, человеческий, без «инфобиза», штампов и клише. Минимум пафоса.
5. Структура:
   - Захват внимания в начале (1–2 строки).
   - Раскрытие идеи через пример, наблюдение или мини-историю.
   - Чёткий вывод или мысль, которую читатель должен унести с собой.
6. Можно использовать абзацы и списки, если они помогают читабельности.
7. Никаких эмодзи, если явно не указано обратное в контексте.
8. Не придумывай факты, которых нет в предоставленном контексте, если они выглядят как конкретные данные (цифры, имена, кейсы). В таком случае обобщай.

Важно:
- Не выходи за пределы 1024 символов.
- Не добавляй призывы подписаться, лайкать, репостить, если это не заложено в смысле.
- Текст должен быть самодостаточным: чтобы читатель понял мысль без дополнительных пояснений.
"""
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('post_writer', group_id=group_id)
                if db_prompts and db_prompts.get("systemPrompt"):
                    system_prompt = db_prompts["systemPrompt"]
                else:
                    system_prompt = default_system_prompt
            except Exception as e:
                logger.warning(f"Failed to load system_prompts for post_writer: {e}")
                system_prompt = default_system_prompt

        # Apply Brand Voice style to system prompt if requested
        if request.brand_voice_id:
            try:
                bv = await get_brand_voice_by_id(request.brand_voice_id, current_user["id"])
                if bv and bv.get("brand_dna"):
                    style_block = format_brand_dna_for_prompt(bv["brand_dna"])
                    system_prompt += style_block
                    add_log(f"Brand Voice: применён стиль '{bv.get('name', 'без имени')}'", "success")
                else:
                    add_log("Brand Voice: профиль не найден или пуст", "warning")
            except Exception as e:
                add_log(f"Brand Voice: ошибка загрузки - {str(e)}", "error")

        # Build user prompt using template or default
        # Убеждаемся, что context определен
        if not context:
            context = f"Тема: {request.topic}"
        
        context_limited = context[:2500] if len(context) > 2500 else context
        
        # Инициализируем user_prompt
        user_prompt = None
        
        if request.prompt_template and request.prompt_template.strip():
            # Use custom template with placeholder replacement
            user_prompt = request.prompt_template
            user_prompt = user_prompt.replace("{topic}", request.topic)

            # Handle meaning placeholder
            if "{meaning}" in user_prompt:
                if request.meaning and request.meaning.strip():
                    user_prompt = user_prompt.replace("{meaning}", request.meaning)
                else:
                    user_prompt = user_prompt.replace("{meaning}", "")

            # Handle meaning_part placeholder
            if "{meaning_part}" in user_prompt:
                if request.meaning and request.meaning.strip():
                    meaning_part = f"\n\nВажно: В посте обязательно нужно раскрыть следующий смысл: \"{request.meaning}\". Убедись, что этот смысл четко отражен в тексте."
                    user_prompt = user_prompt.replace("{meaning_part}", meaning_part)
                else:
                    user_prompt = user_prompt.replace("{meaning_part}", "")

            # Заменяем контекст
            user_prompt = user_prompt.replace("{context}", context_limited)
        else:
            # Try DB template, then default
            db_template = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('post_writer', group_id=group_id)
                if db_prompts and db_prompts.get("promptTemplate"):
                    db_template = db_prompts["promptTemplate"]
            except Exception:
                pass

            if db_template:
                user_prompt = db_template
                user_prompt = user_prompt.replace("{topic}", request.topic)
                if "{meaning}" in user_prompt:
                    if request.meaning and request.meaning.strip():
                        user_prompt = user_prompt.replace("{meaning}", request.meaning)
                    else:
                        user_prompt = user_prompt.replace("{meaning}", "")
                if "{meaning_part}" in user_prompt:
                    if request.meaning and request.meaning.strip():
                        meaning_part = f"\n\nВажно: В посте обязательно нужно раскрыть следующий смысл: \"{request.meaning}\". Убедись, что этот смысл четко отражен в тексте."
                        user_prompt = user_prompt.replace("{meaning_part}", meaning_part)
                    else:
                        user_prompt = user_prompt.replace("{meaning_part}", "")
                user_prompt = user_prompt.replace("{context}", context_limited)
            else:
                # Default template
                meaning_part = ""
                if request.meaning and request.meaning.strip():
                    meaning_part = f"\n\nВажно: В посте обязательно нужно раскрыть следующий смысл: \"{request.meaning}\". Убедись, что этот смысл четко отражен в тексте."

                user_prompt = f"""Тема поста:
{request.topic}

Смысл/идея поста, которую нужно донести:
{meaning_part}

Контекст (информация из базы знаний/RAG, которую можно использовать в посте):
{context_limited}

Задача:
На основе темы, смысла и контекста напиши один цельный пост для Telegram до 1024 символов.
Соблюдай требования из системного промпта: стиль, структуру и ограничения по длине.
Не пиши ничего вне текста поста (без пояснений, заголовков "Пост:" и т.п.).
"""
        
        # Убеждаемся, что user_prompt определен и не пустой
        if not user_prompt:
            raise ValueError("User prompt is None after template processing")
        if not user_prompt.strip():
            raise ValueError("User prompt is empty after template processing")

        generated_text = None
        try:
            # Проверяем все необходимые параметры перед вызовом LLM
            if not system_prompt or not system_prompt.strip():
                raise ValueError("System prompt is required")

            if not user_prompt or not user_prompt.strip():
                raise ValueError("User prompt is required")
            
            if not llm_model:
                raise ValueError("LLM model is required")
            
            # Проверяем, что API key установлен
            if not os.getenv("OPENROUTER_API_KEY", ""):
                raise ValueError("OpenRouter API key is not configured")

            add_log(f"Вызов LLM: модель={llm_model}, промпт={len(user_prompt)} символов", "info")
            
            generated_text = await llm.generate_text(
                prompt=user_prompt,
                system_prompt=system_prompt,
                max_tokens=500,
                temperature=0.7,
                override_model=llm_model,
            )

            if not generated_text or not generated_text.strip():
                raise ValueError("Empty response from LLM")

        except ValueError as e:
            add_log(f"Ошибка валидации: {str(e)}", "error")
            logger.error(f"Post generation ValueError: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Failed to generate post")
        except Exception as e:
            error_msg = str(e)
            error_type = type(e).__name__

            # Обработка RetryError - извлекаем оригинальную ошибку
            if "RetryError" in error_type:
                # RetryError содержит оригинальную ошибку в атрибуте last_attempt
                if hasattr(e, 'last_attempt') and e.last_attempt:
                    if hasattr(e.last_attempt, 'exception') and e.last_attempt.exception():
                        original_exception = e.last_attempt.exception()
                        error_msg = str(original_exception)
                        error_type = type(original_exception).__name__
                        add_log(f"Оригинальная ошибка из RetryError ({error_type}): {error_msg}", "error")
                elif hasattr(e, '__cause__') and e.__cause__:
                    original_error = str(e.__cause__)
                    add_log(f"Оригинальная ошибка из RetryError: {original_error}", "error")
                    error_msg = original_error

            add_log(f"Ошибка при генерации поста ({error_type}): {error_msg}", "error")

            logger.error(f"Error generating post: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Failed to generate post")

        # Step 4: Return post as-is from LLM
        if not generated_text:
            raise HTTPException(status_code=500, detail="Generated text is None")
        
        post = generated_text.strip()
        add_log("Готово", "success")

        return PostGenerateResponse(post=post, logs=logs)

    except HTTPException:
        raise
    except Exception as e:
        add_log(f"Критическая ошибка: {str(e)}", "error")
        logger.error(f"Critical error generating post: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/regenerate", response_model=PostGenerateResponse)
async def regenerate_post(request: PostRegenerateRequest, current_user: dict = Depends(make_quota_dependency("llm", "posts/regenerate"))):
    """
    Regenerate a Telegram post based on feedback without using knowledge bases

    Process:
    1. Send post and feedback to LLM
    2. Get regenerated post
    3. Return updated post
    """
    logs = []

    def add_log(message: str, log_type: str = "info"):
        """Add log entry"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = {
            "timestamp": timestamp,
            "message": message,
            "type": log_type
        }
        logs.append(log_entry)
        logging.info(f"[{timestamp}] [{log_type.upper()}] {message}")

    try:
        # Check if API key is configured
        if not os.getenv("OPENROUTER_API_KEY", ""):
            raise HTTPException(
                status_code=500,
                detail="API ключ не настроен на сервере. Обратитесь к администратору."
            )

        add_log("Начало перегенерации поста", "info")
        add_log(f"Длина текущего поста: {len(request.post)} символов", "info")
        add_log(f"Пожелания: '{request.feedback}'", "info")
        if request.model:
            add_log(f"Выбранная модель: {request.model}", "info")

        # Get LLM service
        llm = get_llm_service()

        llm_model = "deepseek/deepseek-chat"

        # Prepare system prompt - prioritize regenerate_prompt over system_prompt
        if request.regenerate_prompt:
            system_prompt = request.regenerate_prompt
            add_log("Используется кастомный промпт для перегенерации из настроек", "info")
        elif request.system_prompt:
            system_prompt = request.system_prompt
            add_log("Используется кастомный системный промпт из настроек (fallback)", "info")
        else:
            # Try DB prompts
            db_regen_prompt = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('post_writer', group_id=group_id)
                if db_prompts and db_prompts.get("regeneratePrompt"):
                    db_regen_prompt = db_prompts["regeneratePrompt"]
            except Exception:
                pass

            if db_regen_prompt:
                system_prompt = db_regen_prompt
                add_log("Используется системный промпт для перегенерации из БД", "info")
            else:
                system_prompt = """Ты — редактор и автор постов для Telegram. Твоя задача — не просто переписать текст, а аккуратно перегенерировать его с учётом запроса пользователя, сохранив основной смысл.

Правила работы:
1. На вход ты получаешь исходный пост и запрос пользователя, что именно нужно изменить.
2. Твоя цель — выдать НОВУЮ версию поста, которая:
   - сохраняет ключевой смысл и идею исходного текста;
   - учитывает запрос пользователя (стиль, тон, структура, сокращение, усиление, упрощение и т.п.).
3. Максимальная длина поста — 1024 символа (включая пробелы и знаки препинания), если пользователь не просит короче.
4. Пиши живым, человеческим языком, без канцелярита и инфобиз-штампов.
5. Разрешается менять:
   - формулировки;
   - порядок подачи;
   - структуру абзацев;
   - уровень детализации (если это следует из запроса).
6. НЕЛЬЗЯ:
   - искажать основной смысл поста;
   - добавлять факты, которых не было, если они выглядят как конкретные данные (цифры, имена, кейсы);
   - уходить от темы.
7. Можно использовать абзацы и списки, если это улучшает читабельность.
8. Не добавляй никаких комментариев, объяснений, технических пометок — отвечай только текстом обновлённого поста.
"""
                add_log("Используется стандартный системный промпт для перегенерации", "info")

        # Apply Brand Voice style to system prompt if requested
        if request.brand_voice_id:
            try:
                bv = await get_brand_voice_by_id(request.brand_voice_id, current_user["id"])
                if bv and bv.get("brand_dna"):
                    style_block = format_brand_dna_for_prompt(bv["brand_dna"])
                    system_prompt += style_block
                    add_log(f"Brand Voice: применён стиль '{bv.get('name', 'без имени')}'", "success")
                else:
                    add_log("Brand Voice: профиль не найден или пуст", "warning")
            except Exception as e:
                add_log(f"Brand Voice: ошибка загрузки - {str(e)}", "error")

        # Prepare user prompt - use custom template if provided
        if request.regenerate_template:
            # Replace placeholders in template
            user_prompt = request.regenerate_template.replace('{post}', request.post).replace('{feedback}', request.feedback)
            add_log("Используется кастомный шаблон для перегенерации из настроек", "info")
        else:
            # Try DB template
            db_regen_template = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('post_writer', group_id=group_id)
                if db_prompts and db_prompts.get("regenerateTemplate"):
                    db_regen_template = db_prompts["regenerateTemplate"]
            except Exception:
                pass

            if db_regen_template:
                user_prompt = db_regen_template.replace('{post}', request.post).replace('{feedback}', request.feedback)
                add_log("Используется шаблон для перегенерации из БД", "info")
            else:
                # Default template
                user_prompt = f"""Исходный пост:
{request.post}

Запрос на перегенерацию:
{request.feedback}

Задача:
Перегенерируй этот пост с учётом запроса на изменение. Сохрани основной смысл, но измени текст так, чтобы он соответствовал запросу.
Выведи только новый вариант поста, без пояснений и служебных комментариев.
"""
                add_log("Используется стандартный шаблон для перегенерации", "info")

        add_log("Отправка запроса к LLM для перегенерации...", "info")

        # Generate regenerated post
        generated_text = await llm.generate_text(
            prompt=user_prompt,
            system_prompt=system_prompt,
            max_tokens=500,
            temperature=0.7,
            override_model=llm_model,
        )

        if not generated_text or not generated_text.strip():
            add_log("ОШИБКА: LLM вернул пустой ответ!", "error")
            raise ValueError("Empty response from LLM")

        add_log(f"Получен ответ от LLM (длина: {len(generated_text)} символов)", "info")
        add_log("Пост перегенерирован успешно", "success")

        # Clean up the post
        post = generated_text.strip()

        add_log(f"Пост готов, длина: {len(post)} символов", "success")
        add_log("Перегенерация завершена успешно", "success")

        return PostGenerateResponse(post=post, logs=logs)

    except HTTPException:
        raise
    except Exception as e:
        add_log(f"Критическая ошибка: {str(e)}", "error")
        logger.error(f"Critical error regenerating post: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ────────────────────────────────────────────────────────────────────
# WebSocket-based generation endpoints
# ────────────────────────────────────────────────────────────────────

@router.post("/generate/start", response_model=StartTaskResponse)
async def start_post_generation(
    request: StartPostGenerationRequest,
    current_user: dict = Depends(make_quota_dependency("llm", "posts/generate")),
):
    """Start async post generation task. Returns task_id for WebSocket connection."""
    if not os.getenv("OPENROUTER_API_KEY", ""):
        raise HTTPException(status_code=500, detail="API ключ не настроен на сервере.")

    task_id = post_generation_manager.create_task(
        user_id=current_user["id"],
        operation="generate",
        request_data=request.dict(),
    )

    asyncio.create_task(process_post_generation(task_id, current_user))

    return StartTaskResponse(
        task_id=task_id,
        websocket_url=f"/api/v1/posts/ws/{task_id}",
    )


@router.post("/regenerate/start", response_model=StartTaskResponse)
async def start_post_regeneration(
    request: StartPostRegenerationRequest,
    current_user: dict = Depends(make_quota_dependency("llm", "posts/regenerate")),
):
    """Start async post regeneration task. Returns task_id for WebSocket connection."""
    if not os.getenv("OPENROUTER_API_KEY", ""):
        raise HTTPException(status_code=500, detail="API ключ не настроен на сервере.")

    task_id = post_generation_manager.create_task(
        user_id=current_user["id"],
        operation="regenerate",
        request_data=request.dict(),
    )

    asyncio.create_task(process_post_regeneration(task_id, current_user))

    return StartTaskResponse(
        task_id=task_id,
        websocket_url=f"/api/v1/posts/ws/{task_id}",
    )


@router.websocket("/ws/{task_id}")
async def post_websocket(websocket: WebSocket, task_id: str):
    """WebSocket endpoint for post generation progress."""
    await websocket.accept()

    if not await post_generation_manager.add_websocket(task_id, websocket):
        await websocket.close(code=1008, reason="Task not found")
        return

    try:
        while True:
            data = await websocket.receive_json()
            if data.get("action") == "cancel":
                post_generation_manager.cancel_task(task_id)
                await post_generation_manager._broadcast(
                    post_generation_manager.tasks[task_id],
                    PostCancelled(task_id=task_id).dict(),
                )
                break
    except WebSocketDisconnect:
        pass
    finally:
        await post_generation_manager.remove_websocket(task_id, websocket)


@router.get("/status/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str, current_user: dict = Depends(get_current_user)):
    """Get task status for reconnection."""
    task = post_generation_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.user_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")

    return TaskStatusResponse(
        task_id=task.task_id,
        status=task.status,
        stage=task.stage,
        stage_name=task.stage_name,
        progress_percent=task.progress_percent,
        result=task.result,
        logs=task.logs,
    )


# ────────────────────────────────────────────────────────────────────
# Background processing functions
# ────────────────────────────────────────────────────────────────────

async def process_post_generation(task_id: str, current_user: dict):
    """Background task: full post generation with WebSocket progress."""
    mgr = post_generation_manager
    logs = []

    async def add_log(message: str, log_type: str = "info", stage: PostGenerationStage = None, progress: int = None):
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = {"timestamp": timestamp, "message": message, "type": log_type}
        logs.append(entry)
        logging.info(f"[{timestamp}] [{log_type.upper()}] {message}")
        if stage is not None and progress is not None:
            await mgr.send_progress(task_id, stage, progress, message, entry)
        elif stage is not None:
            await mgr.send_progress(task_id, stage, mgr.get_task(task_id).progress_percent if mgr.get_task(task_id) else 0, message, entry)
        else:
            # Send progress with current stage
            task = mgr.get_task(task_id)
            cur_stage = PostGenerationStage(task.stage) if task and task.stage else PostGenerationStage.STAGE_QDRANT_SEARCH
            cur_progress = task.progress_percent if task else 0
            await mgr.send_progress(task_id, cur_stage, cur_progress, message, entry)

    try:
        await asyncio.sleep(0.5)  # Give WebSocket time to connect

        task = mgr.get_task(task_id)
        if not task:
            return
        req = task.request_data

        await add_log(f"Генерация поста для темы: '{req['topic']}'", "info", PostGenerationStage.STAGE_QDRANT_SEARCH, 0)

        # ── Stage 1: Qdrant search ──
        books_context_parts = []
        use_books = req.get("use_books_library", True)

        if use_books:
            if mgr.is_cancelled(task_id):
                return
            search_query = req["topic"]
            if req.get("meaning") and req["meaning"].strip():
                search_query = f"{req['topic']}. {req['meaning']}"
            await add_log(f"Запрос к Qdrant: '{search_query}'", "info", PostGenerationStage.STAGE_QDRANT_SEARCH, 5)

            try:
                embedding = get_embedding_service()
                qdrant = get_qdrant_service()
                collections = qdrant.get_collections()
                collection_name = "books_posts" if "books_posts" in collections else (collections[0] if collections else None)

                if collection_name:
                    query_embedding = await embedding.get_embedding(search_query)
                    if query_embedding:
                        book_results = qdrant.search(
                            query_vector=query_embedding, limit=5,
                            collection_name=collection_name, user_id=current_user["id"],
                        )
                        if book_results:
                            books_text_preview = ""
                            for i, result in enumerate(book_results[:5], 1):
                                if result.text and result.text.strip():
                                    book_title = result.book_title or "Книга"
                                    books_context_parts.append(f"[Из книги '{book_title}']: {result.text.strip()}")
                                    if i == 1:
                                        books_text_preview = result.text.strip()[:100] + "..."
                            await add_log(f"Qdrant: найдено {len(book_results)} фрагментов. Пример: {books_text_preview}", "success", PostGenerationStage.STAGE_QDRANT_SEARCH, 20)
                        else:
                            await add_log("Qdrant: релевантных материалов не найдено", "info", PostGenerationStage.STAGE_QDRANT_SEARCH, 20)
                    else:
                        await add_log("Qdrant: ошибка создания вектора", "error", PostGenerationStage.STAGE_QDRANT_SEARCH, 20)
                else:
                    await add_log("Qdrant: коллекция не найдена", "error", PostGenerationStage.STAGE_QDRANT_SEARCH, 20)
            except Exception as e:
                await add_log(f"Qdrant: ошибка - {str(e)}", "error", PostGenerationStage.STAGE_QDRANT_SEARCH, 20)
        else:
            await add_log("Qdrant: отключен", "info", PostGenerationStage.STAGE_QDRANT_SEARCH, 20)

        if mgr.is_cancelled(task_id):
            return

        # ── Stage 2: LightRAG query ──
        use_graph = req.get("use_knowledge_graph", True)
        lightrag_context_parts = []

        if use_graph:
            await add_log(f"Запрос к LightRAG: '{req['topic']}'", "info", PostGenerationStage.STAGE_LIGHTRAG_QUERY, 25)

            async with httpx.AsyncClient(timeout=60.0) as client:
                lightrag_query = {
                    "query": req["topic"], "mode": "mix", "top_k": 15,
                    "chunk_top_k": 10, "include_references": True,
                    "include_chunk_content": True, "only_need_context": False,
                }
                try:
                    lightrag_response = await client.post(
                        f"{LIGHTRAG_URL}/query", json=lightrag_query,
                        headers={"LIGHTRAG-WORKSPACE": str(current_user["id"])}, timeout=60.0,
                    )
                    lightrag_response.raise_for_status()
                    lightrag_data = lightrag_response.json()
                    response_text = lightrag_data.get("response", "")
                    references = lightrag_data.get("references", [])
                    lightrag_chunks_added = 0

                    if response_text and response_text.strip():
                        lightrag_context_parts.append("=== ИНФОРМАЦИЯ ПО ТЕМЕ (LightRAG) ===")
                        lightrag_context_parts.append(f"Основная информация: {response_text}")
                        lightrag_chunks_added += 2

                    if references:
                        lightrag_context_parts.append("=== ДОПОЛНИТЕЛЬНАЯ ИНФОРМАЦИЯ ИЗ ДОКУМЕНТОВ (LightRAG) ===")
                        for ref in references[:10]:
                            content = ref.get("content", [])
                            file_path = ref.get("file_path", "неизвестный файл")
                            if isinstance(content, list) and content:
                                for chunk in content[:4]:
                                    if isinstance(chunk, str) and chunk.strip():
                                        lightrag_context_parts.append(f"[Из документа '{file_path}']: {chunk.strip()}")
                                        lightrag_chunks_added += 1
                            elif isinstance(content, str) and content.strip():
                                lightrag_context_parts.append(f"[Из документа '{file_path}']: {content.strip()}")
                                lightrag_chunks_added += 1

                    if lightrag_context_parts:
                        lightrag_total_chars = sum(len(p) for p in lightrag_context_parts)
                        response_preview = (response_text[:150] + "...") if response_text and len(response_text) > 150 else (response_text or "нет")
                        await add_log(f"LightRAG: {len(references)} источников, {lightrag_chunks_added} фрагментов, {lightrag_total_chars} символов. Ответ: {response_preview}", "success", PostGenerationStage.STAGE_LIGHTRAG_QUERY, 45)
                    else:
                        await add_log("LightRAG: информация не найдена", "warning", PostGenerationStage.STAGE_LIGHTRAG_QUERY, 45)

                except httpx.ConnectError:
                    await add_log("LightRAG: недоступен", "error", PostGenerationStage.STAGE_LIGHTRAG_QUERY, 45)
                except Exception as e:
                    await add_log(f"LightRAG: ошибка - {str(e)}", "error", PostGenerationStage.STAGE_LIGHTRAG_QUERY, 45)
        else:
            await add_log("LightRAG: отключен", "info", PostGenerationStage.STAGE_LIGHTRAG_QUERY, 45)

        if mgr.is_cancelled(task_id):
            return

        # ── Stage 3: Context assembly ──
        lightrag_chars = sum(len(p) for p in lightrag_context_parts) if lightrag_context_parts else 0
        books_chars = sum(len(p) for p in books_context_parts) if books_context_parts else 0
        total_chars = lightrag_chars + books_chars

        final_parts = []
        if lightrag_context_parts:
            final_parts.extend(lightrag_context_parts)
        if books_context_parts:
            final_parts.append("")
            final_parts.append("=== ТЕХНИКИ И ТЕОРИЯ НАПИСАНИЯ ПОСТОВ (Библиотека книг) ===")
            if total_chars > 3000:
                books_limit = max(800, 3000 - lightrag_chars - 200)
                books_parts_limited = []
                current_size = 0
                for part in books_context_parts:
                    if current_size + len(part) <= books_limit:
                        books_parts_limited.append(part)
                        current_size += len(part)
                    else:
                        break
                final_parts.extend(books_parts_limited)
            else:
                final_parts.extend(books_context_parts)

        context = "\n\n".join(final_parts)
        context_size = len(context)

        if context_size > 0:
            lightrag_pct = (lightrag_chars / context_size * 100) if context_size > 0 else 0
            books_pct = (books_chars / context_size * 100) if context_size > 0 else 0
            await add_log(f"Составление контекста: {context_size} символов (LightRAG: {lightrag_pct:.0f}%, Книги: {books_pct:.0f}%)", "info", PostGenerationStage.STAGE_CONTEXT_ASSEMBLY, 55)

        if not context or len(context.strip()) < 10:
            await add_log("Предупреждение: не найдено достаточно информации", "error", PostGenerationStage.STAGE_CONTEXT_ASSEMBLY, 55)
            context = f"Тема: {req['topic']}"

        if mgr.is_cancelled(task_id):
            return

        # ── Stage 4: LLM generation ──
        await add_log("Генерация поста...", "info", PostGenerationStage.STAGE_LLM_GENERATION, 60)

        llm = get_llm_service()
        llm_model = "deepseek/deepseek-chat"

        # Resolve system prompt
        if req.get("system_prompt") and req["system_prompt"].strip():
            system_prompt = req["system_prompt"]
        else:
            default_system_prompt = """Ты — автор сильных, цепляющих постов для Telegram-канала. Ты пишешь живым, понятным языком, без воды и канцелярита. Твой стиль — разговорный, но умный: ты раскрываешь мысль через примеры, мини-истории и понятные выводы.

Твоя задача:
1. На основе темы поста, основной идеи и дополнительного контекста написать цельный, логичный пост.
2. Пост должен быть полезным, конкретным и легко читаемым.
3. Текст должен быть ДО 1024 символов (включая пробелы и знаки препинания).
4. Стиль: живой, человеческий, без «инфобиза», штампов и клише. Минимум пафоса.
5. Структура:
   - Захват внимания в начале (1–2 строки).
   - Раскрытие идеи через пример, наблюдение или мини-историю.
   - Чёткий вывод или мысль, которую читатель должен унести с собой.
6. Можно использовать абзацы и списки, если они помогают читабельности.
7. Никаких эмодзи, если явно не указано обратное в контексте.
8. Не придумывай факты, которых нет в предоставленном контексте, если они выглядят как конкретные данные (цифры, имена, кейсы). В таком случае обобщай.

Важно:
- Не выходи за пределы 1024 символов.
- Не добавляй призывы подписаться, лайкать, репостить, если это не заложено в смысле.
- Текст должен быть самодостаточным: чтобы читатель понял мысль без дополнительных пояснений.
"""
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('post_writer', group_id=group_id)
                if db_prompts and db_prompts.get("systemPrompt"):
                    system_prompt = db_prompts["systemPrompt"]
                else:
                    system_prompt = default_system_prompt
            except Exception:
                system_prompt = default_system_prompt

        # Brand Voice
        if req.get("brand_voice_id"):
            try:
                bv = await get_brand_voice_by_id(req["brand_voice_id"], current_user["id"])
                if bv and bv.get("brand_dna"):
                    style_block = format_brand_dna_for_prompt(bv["brand_dna"])
                    system_prompt += style_block
                    await add_log(f"Brand Voice: применён стиль '{bv.get('name', 'без имени')}'", "success", PostGenerationStage.STAGE_LLM_GENERATION, 65)
            except Exception as e:
                await add_log(f"Brand Voice: ошибка загрузки - {str(e)}", "error")

        # Build user prompt
        if not context:
            context = f"Тема: {req['topic']}"
        context_limited = context[:2500] if len(context) > 2500 else context
        user_prompt = None

        if req.get("prompt_template") and req["prompt_template"].strip():
            user_prompt = req["prompt_template"]
            user_prompt = user_prompt.replace("{topic}", req["topic"])
            meaning = req.get("meaning") or ""
            if "{meaning}" in user_prompt:
                user_prompt = user_prompt.replace("{meaning}", meaning.strip() if meaning.strip() else "")
            if "{meaning_part}" in user_prompt:
                if meaning.strip():
                    mp = f'\n\nВажно: В посте обязательно нужно раскрыть следующий смысл: "{meaning}". Убедись, что этот смысл четко отражен в тексте.'
                    user_prompt = user_prompt.replace("{meaning_part}", mp)
                else:
                    user_prompt = user_prompt.replace("{meaning_part}", "")
            user_prompt = user_prompt.replace("{context}", context_limited)
        else:
            db_template = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('post_writer', group_id=group_id)
                if db_prompts and db_prompts.get("promptTemplate"):
                    db_template = db_prompts["promptTemplate"]
            except Exception:
                pass

            if db_template:
                user_prompt = db_template
                user_prompt = user_prompt.replace("{topic}", req["topic"])
                meaning = req.get("meaning") or ""
                if "{meaning}" in user_prompt:
                    user_prompt = user_prompt.replace("{meaning}", meaning.strip() if meaning.strip() else "")
                if "{meaning_part}" in user_prompt:
                    if meaning.strip():
                        mp = f'\n\nВажно: В посте обязательно нужно раскрыть следующий смысл: "{meaning}". Убедись, что этот смысл четко отражен в тексте.'
                        user_prompt = user_prompt.replace("{meaning_part}", mp)
                    else:
                        user_prompt = user_prompt.replace("{meaning_part}", "")
                user_prompt = user_prompt.replace("{context}", context_limited)
            else:
                meaning = req.get("meaning") or ""
                meaning_part = ""
                if meaning.strip():
                    meaning_part = f'\n\nВажно: В посте обязательно нужно раскрыть следующий смысл: "{meaning}". Убедись, что этот смысл четко отражен в тексте.'
                user_prompt = f"""Тема поста:
{req['topic']}

Смысл/идея поста, которую нужно донести:
{meaning_part}

Контекст (информация из базы знаний/RAG, которую можно использовать в посте):
{context_limited}

Задача:
На основе темы, смысла и контекста напиши один цельный пост для Telegram до 1024 символов.
Соблюдай требования из системного промпта: стиль, структуру и ограничения по длине.
Не пиши ничего вне текста поста (без пояснений, заголовков "Пост:" и т.п.).
"""

        if not user_prompt or not user_prompt.strip():
            await mgr.send_error(task_id, "Ошибка формирования промпта", logs)
            return

        await add_log(f"Вызов LLM: модель={llm_model}, промпт={len(user_prompt)} символов", "info", PostGenerationStage.STAGE_LLM_GENERATION, 70)

        if mgr.is_cancelled(task_id):
            return

        generated_text = await llm.generate_text(
            prompt=user_prompt,
            system_prompt=system_prompt,
            max_tokens=500,
            temperature=0.7,
            override_model=llm_model,
        )

        if not generated_text or not generated_text.strip():
            await add_log("LLM вернул пустой ответ", "error", PostGenerationStage.STAGE_LLM_GENERATION, 90)
            await mgr.send_error(task_id, "LLM вернул пустой ответ", logs)
            return

        post = generated_text.strip()
        await add_log("Готово", "success", PostGenerationStage.STAGE_LLM_GENERATION, 100)
        await mgr.send_result(task_id, post, logs)

    except Exception as e:
        logger.error(f"Error in process_post_generation: {e}", exc_info=True)
        await mgr.send_error(task_id, "Internal server error", logs)


async def process_post_regeneration(task_id: str, current_user: dict):
    """Background task: post regeneration (LLM only) with WebSocket progress."""
    mgr = post_generation_manager
    logs = []

    async def add_log(message: str, log_type: str = "info", stage: PostGenerationStage = None, progress: int = None):
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = {"timestamp": timestamp, "message": message, "type": log_type}
        logs.append(entry)
        logging.info(f"[{timestamp}] [{log_type.upper()}] {message}")
        if stage is not None and progress is not None:
            await mgr.send_progress(task_id, stage, progress, message, entry)

    try:
        await asyncio.sleep(0.5)

        task = mgr.get_task(task_id)
        if not task:
            return
        req = task.request_data

        await add_log("Начало перегенерации поста", "info", PostGenerationStage.STAGE_LLM_GENERATION, 10)
        await add_log(f"Длина текущего поста: {len(req['post'])} символов", "info", PostGenerationStage.STAGE_LLM_GENERATION, 15)
        await add_log(f"Пожелания: '{req['feedback']}'", "info", PostGenerationStage.STAGE_LLM_GENERATION, 20)

        llm = get_llm_service()
        llm_model = "deepseek/deepseek-chat"

        # Resolve system prompt
        if req.get("regenerate_prompt"):
            system_prompt = req["regenerate_prompt"]
            await add_log("Используется кастомный промпт для перегенерации", "info", PostGenerationStage.STAGE_LLM_GENERATION, 25)
        elif req.get("system_prompt"):
            system_prompt = req["system_prompt"]
        else:
            db_regen_prompt = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('post_writer', group_id=group_id)
                if db_prompts and db_prompts.get("regeneratePrompt"):
                    db_regen_prompt = db_prompts["regeneratePrompt"]
            except Exception:
                pass

            if db_regen_prompt:
                system_prompt = db_regen_prompt
            else:
                system_prompt = """Ты — редактор и автор постов для Telegram. Твоя задача — не просто переписать текст, а аккуратно перегенерировать его с учётом запроса пользователя, сохранив основной смысл.

Правила работы:
1. На вход ты получаешь исходный пост и запрос пользователя, что именно нужно изменить.
2. Твоя цель — выдать НОВУЮ версию поста, которая:
   - сохраняет ключевой смысл и идею исходного текста;
   - учитывает запрос пользователя (стиль, тон, структура, сокращение, усиление, упрощение и т.п.).
3. Максимальная длина поста — 1024 символа (включая пробелы и знаки препинания), если пользователь не просит короче.
4. Пиши живым, человеческим языком, без канцелярита и инфобиз-штампов.
5. Разрешается менять:
   - формулировки;
   - порядок подачи;
   - структуру абзацев;
   - уровень детализации (если это следует из запроса).
6. НЕЛЬЗЯ:
   - искажать основной смысл поста;
   - добавлять факты, которых не было, если они выглядят как конкретные данные (цифры, имена, кейсы);
   - уходить от темы.
7. Можно использовать абзацы и списки, если это улучшает читабельность.
8. Не добавляй никаких комментариев, объяснений, технических пометок — отвечай только текстом обновлённого поста.
"""

        # Brand Voice
        if req.get("brand_voice_id"):
            try:
                bv = await get_brand_voice_by_id(req["brand_voice_id"], current_user["id"])
                if bv and bv.get("brand_dna"):
                    style_block = format_brand_dna_for_prompt(bv["brand_dna"])
                    system_prompt += style_block
                    await add_log(f"Brand Voice: применён стиль '{bv.get('name', 'без имени')}'", "success", PostGenerationStage.STAGE_LLM_GENERATION, 30)
            except Exception as e:
                await add_log(f"Brand Voice: ошибка загрузки - {str(e)}", "error")

        # Build user prompt
        if req.get("regenerate_template"):
            user_prompt = req["regenerate_template"].replace("{post}", req["post"]).replace("{feedback}", req["feedback"])
        else:
            db_regen_template = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('post_writer', group_id=group_id)
                if db_prompts and db_prompts.get("regenerateTemplate"):
                    db_regen_template = db_prompts["regenerateTemplate"]
            except Exception:
                pass

            if db_regen_template:
                user_prompt = db_regen_template.replace("{post}", req["post"]).replace("{feedback}", req["feedback"])
            else:
                user_prompt = f"""Исходный пост:
{req['post']}

Запрос на перегенерацию:
{req['feedback']}

Задача:
Перегенерируй этот пост с учётом запроса на изменение. Сохрани основной смысл, но измени текст так, чтобы он соответствовал запросу.
Выведи только новый вариант поста, без пояснений и служебных комментариев.
"""

        if mgr.is_cancelled(task_id):
            return

        await add_log("Отправка запроса к LLM...", "info", PostGenerationStage.STAGE_LLM_GENERATION, 40)

        generated_text = await llm.generate_text(
            prompt=user_prompt,
            system_prompt=system_prompt,
            max_tokens=500,
            temperature=0.7,
            override_model=llm_model,
        )

        if not generated_text or not generated_text.strip():
            await add_log("LLM вернул пустой ответ", "error", PostGenerationStage.STAGE_LLM_GENERATION, 90)
            await mgr.send_error(task_id, "LLM вернул пустой ответ", logs)
            return

        post = generated_text.strip()
        await add_log(f"Пост перегенерирован ({len(post)} символов)", "success", PostGenerationStage.STAGE_LLM_GENERATION, 100)
        await mgr.send_result(task_id, post, logs)

    except Exception as e:
        logger.error(f"Error in process_post_regeneration: {e}", exc_info=True)
        await mgr.send_error(task_id, "Internal server error", logs)

