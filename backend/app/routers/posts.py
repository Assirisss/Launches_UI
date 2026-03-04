"""Posts generation router.

This router handles Telegram post generation:
- Generate posts using LightRAG knowledge graph + books library
- Regenerate posts based on feedback
"""
import logging
import os
from typing import Optional, List, Dict
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
import httpx

from backend.app.services import LLMService, EmbeddingService, QdrantService
from backend.app.core.dependencies import get_current_user, make_quota_dependency
from backend.app.services.brand_voice_service import get_brand_voice_by_id, format_brand_dna_for_prompt
from backend.app.services.system_prompts_service import get_system_prompt

router = APIRouter(prefix="/posts", tags=["Posts"])
logger = logging.getLogger(__name__)

LIGHTRAG_URL = os.getenv("LIGHTRAG_URL", "http://lightrag:9621")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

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
        # Check if DeepSeek API key is configured
        if not DEEPSEEK_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="DeepSeek API ключ не настроен на сервере. Обратитесь к администратору."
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

        # Always use DeepSeek model
        llm_model = "deepseek-chat"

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
            if not DEEPSEEK_API_KEY:
                raise ValueError("DeepSeek API key is not configured")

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
        # Check if DeepSeek API key is configured
        if not DEEPSEEK_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="DeepSeek API ключ не настроен на сервере. Обратитесь к администратору."
            )

        add_log("Начало перегенерации поста", "info")
        add_log(f"Длина текущего поста: {len(request.post)} символов", "info")
        add_log(f"Пожелания: '{request.feedback}'", "info")
        if request.model:
            add_log(f"Выбранная модель: {request.model}", "info")

        # Get LLM service
        llm = get_llm_service()

        # Always use DeepSeek model
        llm_model = "deepseek-chat"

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

