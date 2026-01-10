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
from backend.app.services.llm_service import get_user_api_key
from backend.app.services.embedding_service import get_user_embedding_api_key
from backend.app.core.dependencies import get_current_user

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


# Endpoints

@router.post("/generate", response_model=PostGenerateResponse)
async def generate_post(request: PostGenerateRequest, current_user: dict = Depends(get_current_user)):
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
        # Check if user has API key configured
        user_api_key = await get_user_api_key(current_user["id"])
        if not user_api_key:
            raise HTTPException(
                status_code=403,
                detail="API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ."
            )

        add_log(f"Начало генерации поста для темы: '{request.topic}'", "info")
        if request.meaning:
            add_log(f"Смысл поста: '{request.meaning}'", "info")
        if request.model:
            add_log(f"Выбранная модель: {request.model}", "info")

        # Step 1: Search for writing techniques in books library (if enabled)
        books_context_parts = []
        use_books = request.use_books_library if request.use_books_library is not None else True

        if use_books:
            add_log("Поиск техник написания постов в библиотеке книг...", "info")
            try:
                embedding = get_embedding_service(api_key=user_api_key)
                qdrant = get_qdrant_service()

                # Check if collection exists
                try:
                    collections = qdrant.get_collections()
                    add_log(f"Доступные коллекции в Qdrant: {collections}", "info")
                    if "books_posts" not in collections:
                        add_log("Коллекция 'books_posts' не найдена в Qdrant", "error")
                        # Try to get collection info to see what's available
                        if collections:
                            add_log(f"Используем первую доступную коллекцию: {collections[0]}", "info")
                            collection_name = collections[0]
                        else:
                            add_log("В Qdrant нет коллекций. Загрузите книги в библиотеку.", "error")
                            collection_name = None
                    else:
                        collection_name = "books_posts"
                        # Check collection info
                        try:
                            collection_info = qdrant.get_collection_info(collection_name)
                            points_count = collection_info.get("vectors_count", 0)
                            add_log(f"Коллекция '{collection_name}' содержит {points_count} точек", "info")
                            if points_count == 0:
                                add_log("Коллекция пуста. Загрузите книги в библиотеку.", "error")
                        except Exception as e:
                            add_log(f"Не удалось получить информацию о коллекции: {str(e)}", "error")
                except Exception as e:
                    add_log(f"Ошибка при проверке коллекций: {str(e)}", "error")
                    collection_name = "books_posts"  # Try default anyway

                if collection_name:
                    # Create search query - combine topic and meaning if available
                    search_query = request.topic
                    if request.meaning and request.meaning.strip():
                        search_query = f"{request.topic}. {request.meaning}"

                    add_log(f"Поисковый запрос: '{search_query}'", "info")

                    # Generate embedding for query
                    query_embedding = await embedding.get_embedding(search_query)

                    if query_embedding:
                        add_log(f"Вектор запроса создан, размер: {len(query_embedding)}", "info")
                        # Search in books library
                        book_results = qdrant.search(
                            query_vector=query_embedding,
                            limit=5,  # Get top 5 most relevant chunks
                            collection_name=collection_name,
                            user_id=current_user["id"]  # Filter by user for multi-user isolation
                        )

                        add_log(f"Поиск выполнен, получено результатов: {len(book_results) if book_results else 0}", "info")

                        if book_results:
                            add_log(f"Найдено {len(book_results)} релевантных фрагментов из книг по написанию постов", "success")
                            for i, result in enumerate(book_results[:5], 1):  # Limit to top 5
                                if result.text and result.text.strip():
                                    book_title = result.book_title or "Книга по написанию постов"
                                    score = result.score if hasattr(result, 'score') else 0.0
                                    add_log(f"Фрагмент {i}: из '{book_title}' (score: {score:.4f})", "info")
                                    books_context_parts.append(
                                        f"[Из книги '{book_title}']: {result.text.strip()}"
                                    )
                        else:
                            add_log("В библиотеке книг не найдено релевантных материалов", "info")
                    else:
                        add_log("Не удалось создать вектор для поиска в библиотеке", "error")
                else:
                    add_log("Не удалось определить коллекцию для поиска", "error")
            except Exception as e:
                import traceback
                error_details = traceback.format_exc()
                add_log(f"Ошибка при поиске в библиотеке книг: {str(e)}", "error")
                add_log(f"Детали ошибки: {error_details}", "error")
                # Continue without books context if search fails
        else:
            add_log("Использование библиотеки книг отключено", "info")

        # Step 2: Search for information in LightRAG (only if enabled)
        use_graph = request.use_knowledge_graph if request.use_knowledge_graph is not None else True

        context_parts = []

        # Add books context first (writing techniques and theory)
        if books_context_parts:
            context_parts.append("=== ТЕХНИКИ И ТЕОРИЯ НАПИСАНИЯ ПОСТОВ ===")
            context_parts.extend(books_context_parts)
            context_parts.append("")  # Empty line separator

        if use_graph:
            add_log("Поиск информации об эксперте в LightRAG...", "info")
            add_log("Используется режим 'mix' с графом знаний", "info")

            async with httpx.AsyncClient(timeout=60.0) as client:
                # Query LightRAG for information
                lightrag_query = {
                    "query": request.topic,
                    "mode": "mix",  # Uses knowledge graph
                    "top_k": 10,
                    "chunk_top_k": 5,
                    "include_references": True,
                    "include_chunk_content": True,
                    "only_need_context": False,  # We need the response too
                }

                try:
                    lightrag_response = await client.post(
                        f"{LIGHTRAG_URL}/query",
                        json=lightrag_query,
                        headers={"LIGHTRAG-WORKSPACE": str(current_user["id"])},  # User isolation
                        timeout=60.0
                    )
                    lightrag_response.raise_for_status()
                    lightrag_data = lightrag_response.json()

                    # Extract information from LightRAG response
                    response_text = lightrag_data.get("response", "")
                    references = lightrag_data.get("references", [])

                    add_log(f"Найдено {len(references)} источников информации", "success")

                    # Add LightRAG information
                    if response_text:
                        context_parts.append("=== ИНФОРМАЦИЯ ПО ТЕМЕ ===")
                        context_parts.append(f"Основная информация: {response_text}")

                    # Add chunk content from references
                    for ref in references[:5]:  # Limit to 5 references
                        content = ref.get("content", [])
                        if isinstance(content, list):
                            for chunk in content[:2]:  # Max 2 chunks per reference
                                if isinstance(chunk, str) and chunk.strip():
                                    context_parts.append(chunk.strip())
                        elif isinstance(content, str) and content.strip():
                            context_parts.append(content.strip())

                    total_parts = len(context_parts)
                    books_parts = len(books_context_parts)
                    lightrag_parts = total_parts - books_parts
                    add_log(f"Собрано {total_parts} фрагментов контекста ({books_parts} из книг, {lightrag_parts} из LightRAG)", "info")

                except httpx.ConnectError:
                    add_log("Ошибка: LightRAG недоступен", "error")
                    if not context_parts:
                        context_parts.append(f"Тема: {request.topic}")
                except Exception as e:
                    add_log(f"Ошибка при запросе к LightRAG: {str(e)}", "error")
                    if not context_parts:
                        context_parts.append(f"Тема: {request.topic}")
        else:
            add_log("Использование LightRAG отключено", "info")
            if not context_parts:
                context_parts.append(f"Тема: {request.topic}")

        # Build final context
        context = "\n\n".join(context_parts[:15])  # Limit total chunks (increased for books)

        if not context:
            add_log("Предупреждение: не найдено достаточно информации", "error")
            context = f"Тема: {request.topic}"

        # Step 3: Generate post using LLM
        add_log("Генерация поста с помощью LLM...", "info")

        llm = get_llm_service()
        llm.set_api_key(user_api_key)  # Use user's API key

        # Map UI model to API model name
        # If api_model is provided (for custom models), use it directly
        if request.api_model and request.api_model.strip():
            llm_model = request.api_model
            add_log(f"Используется кастомная модель: {llm_model}", "info")
        else:
            # Use default mapping for standard models
            model_map = {
                "gpt-4o": "openai/gpt-4o",
                "gpt-4o-mini": "openai/gpt-4o-mini",
                "gpt-4.1": "openai/gpt-4.1",
                "claude-sonnet-4": "anthropic/claude-sonnet-4",
                "claude-opus-4": "anthropic/claude-opus-4",
                "deepseek-v3": "deepseek/deepseek-chat-v3.1",
            }
            model_value = (request.model or "gpt-4o").lower()
            llm_model = model_map.get(model_value, "openai/gpt-4o")

        # Use custom system prompt if provided, otherwise use default
        add_log(f"DEBUG: request.system_prompt присутствует: {request.system_prompt is not None}", "info")
        if request.system_prompt:
            add_log(f"DEBUG: request.system_prompt не пустой: {bool(request.system_prompt.strip())}", "info")
            add_log(f"DEBUG: Длина request.system_prompt: {len(request.system_prompt)}", "info")

        if request.system_prompt and request.system_prompt.strip():
            system_prompt = request.system_prompt
            add_log("Используется кастомный системный промпт", "info")
            add_log(f"Длина системного промпта: {len(system_prompt)} символов", "info")
            add_log(f"Первые 200 символов системного промпта: {system_prompt[:200]}...", "info")
        else:
            add_log("Используется системный промпт по умолчанию", "info")
            add_log(f"DEBUG: request.system_prompt был: {repr(request.system_prompt)}", "info")
            system_prompt = """Ты — автор сильных, цепляющих постов для Telegram-канала. Ты пишешь живым, понятным языком, без воды и канцелярита. Твой стиль — разговорный, но умный: ты раскрываешь мысль через примеры, мини-истории и понятные выводы.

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

        # Build user prompt using template or default
        if request.prompt_template and request.prompt_template.strip():
            # Use custom template with placeholder replacement
            add_log("Используется кастомный шаблон промпта", "info")
            user_prompt = request.prompt_template

            # Validate required placeholders
            if "{topic}" not in user_prompt:
                add_log("Предупреждение: шаблон не содержит плейсхолдер {topic}", "error")
            if "{context}" not in user_prompt:
                add_log("Предупреждение: шаблон не содержит плейсхолдер {context}", "error")

            # Replace placeholders (use replace() for all occurrences)
            user_prompt = user_prompt.replace("{topic}", request.topic)

            # Handle meaning placeholder
            if "{meaning}" in user_prompt:
                if request.meaning and request.meaning.strip():
                    user_prompt = user_prompt.replace("{meaning}", request.meaning)
                else:
                    user_prompt = user_prompt.replace("{meaning}", "")

            # Handle meaning_part placeholder (formatted meaning)
            if "{meaning_part}" in user_prompt:
                if request.meaning and request.meaning.strip():
                    meaning_part = f"\n\nВажно: В посте обязательно нужно раскрыть следующий смысл: \"{request.meaning}\". Убедись, что этот смысл четко отражен в тексте."
                    user_prompt = user_prompt.replace("{meaning_part}", meaning_part)
                else:
                    user_prompt = user_prompt.replace("{meaning_part}", "")

            # Ограничиваем контекст для кастомного шаблона тоже
            context_limited = context[:1500] if len(context) > 1500 else context
            user_prompt = user_prompt.replace("{context}", context_limited)
        else:
            # Use default template
            meaning_part = ""
            if request.meaning and request.meaning.strip():
                meaning_part = f"\n\nВажно: В посте обязательно нужно раскрыть следующий смысл: \"{request.meaning}\". Убедись, что этот смысл четко отражен в тексте."

            # Ограничиваем контекст
            context_limited = context[:1500] if len(context) > 1500 else context

            user_prompt = f"""Тема поста:
{topic}

Смысл/идея поста, которую нужно донести:
{meaning_part}

Контекст (информация из базы знаний/RAG, которую можно использовать в посте):
{context}

Задача:
На основе темы, смысла и контекста напиши один цельный пост для Telegram до 1024 символов.
Соблюдай требования из системного промпта: стиль, структуру и ограничения по длине.
Не пиши ничего вне текста поста (без пояснений, заголовков "Пост:" и т.п.).
"""

        try:
            # Логируем перед отправкой в LLM
            add_log(f"Отправка запроса в LLM с моделью: {llm_model}", "info")
            add_log(f"Системный промпт: {system_prompt[:100]}..." if len(system_prompt) > 100 else f"Системный промпт: {system_prompt}", "info")
            add_log(f"User промпт (первые 200 символов): {user_prompt[:200]}...", "info")

            # Убеждаемся, что системный промпт действительно передается
            if not system_prompt or not system_prompt.strip():
                add_log("ОШИБКА: Системный промпт пустой!", "error")
                raise ValueError("System prompt is required")

            # Проверяем, что системный промпт содержит инструкции по форматированию
            if "ФОРМАТИРОВАНИЯ" not in system_prompt and "форматирование" not in system_prompt.lower():
                add_log("ПРЕДУПРЕЖДЕНИЕ: Системный промпт не содержит инструкций по форматированию!", "error")

            add_log(f"Системный промпт содержит {len(system_prompt)} символов", "info")
            add_log(f"User промпт содержит {len(user_prompt)} символов", "info")

            # КРИТИЧЕСКАЯ ПРОВЕРКА перед вызовом LLM
            add_log(f"DEBUG: Перед вызовом llm.generate_text:", "info")
            add_log(f"DEBUG: - system_prompt is None: {system_prompt is None}", "info")
            add_log(f"DEBUG: - system_prompt пустой: {not system_prompt or not system_prompt.strip()}", "info")
            add_log(f"DEBUG: - system_prompt длина: {len(system_prompt) if system_prompt else 0}", "info")

            if not system_prompt or not system_prompt.strip():
                add_log("КРИТИЧЕСКАЯ ОШИБКА: system_prompt пустой перед вызовом LLM!", "error")
                raise ValueError("System prompt is empty before LLM call")

            generated_text = await llm.generate_text(
                prompt=user_prompt,
                system_prompt=system_prompt,  # ПЕРЕДАЕМ system_prompt
                max_tokens=500,  # Увеличиваем для лучшего качества
                temperature=0.7,  # Немного снижаем для более точного следования инструкциям
                override_model=llm_model,
            )

            # Логируем ответ модели в консоль в чистом виде
            print("=" * 80)
            print("ОТВЕТ МОДЕЛИ (ЧИСТЫЙ ВИД):")
            print("=" * 80)
            print(generated_text)
            print("=" * 80)
            logging.info("=" * 80)
            logging.info("ОТВЕТ МОДЕЛИ (ЧИСТЫЙ ВИД):")
            logging.info("=" * 80)
            logging.info(generated_text)
            logging.info("=" * 80)

            # Проверяем, что ответ получен
            if not generated_text or not generated_text.strip():
                add_log("ОШИБКА: LLM вернул пустой ответ!", "error")
                raise ValueError("Empty response from LLM")

            # Проверяем наличие форматирования в ответе
            has_bold = "**" in generated_text or "*" in generated_text
            has_spoiler = "||" in generated_text
            has_code = "`" in generated_text

            if not (has_bold or has_spoiler or has_code):
                add_log("ПРЕДУПРЕЖДЕНИЕ: Сгенерированный пост не содержит форматирования Telegram!", "error")
                add_log("Возможно, модель не следует инструкциям из системного промпта", "error")
            else:
                add_log(f"Пост содержит форматирование: жирный={has_bold}, спойлер={has_spoiler}, код={has_code}", "success")

            add_log(f"Получен ответ от LLM (длина: {len(generated_text)} символов)", "info")

            add_log("Пост сгенерирован успешно", "success")

        except Exception as e:
            add_log(f"Ошибка при генерации поста: {str(e)}", "error")
            raise HTTPException(status_code=500, detail=f"Failed to generate post: {str(e)}")

        # Step 4: Return post as-is from LLM
        add_log("Подготовка поста...", "info")

        # Only remove leading/trailing whitespace, keep everything else as-is
        post = generated_text.strip()

        add_log(f"Пост готов, длина: {len(post)} символов", "success")
        add_log("Генерация завершена успешно", "success")

        return PostGenerateResponse(post=post, logs=logs)

    except HTTPException:
        raise
    except Exception as e:
        add_log(f"Критическая ошибка: {str(e)}", "error")
        raise HTTPException(status_code=500, detail=f"Error generating post: {str(e)}")


@router.post("/regenerate", response_model=PostGenerateResponse)
async def regenerate_post(request: PostRegenerateRequest, current_user: dict = Depends(get_current_user)):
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
        # Check if user has API key configured
        user_api_key = await get_user_api_key(current_user["id"])
        if not user_api_key:
            raise HTTPException(
                status_code=403,
                detail="API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ."
            )

        add_log("Начало перегенерации поста", "info")
        add_log(f"Длина текущего поста: {len(request.post)} символов", "info")
        add_log(f"Пожелания: '{request.feedback}'", "info")
        if request.model:
            add_log(f"Выбранная модель: {request.model}", "info")

        # Get LLM service
        llm = get_llm_service()
        llm.set_api_key(user_api_key)  # Use user's API key

        # Determine model to use
        llm_model = request.api_model if request.api_model else request.model

        # Prepare system prompt - prioritize regenerate_prompt over system_prompt
        if request.regenerate_prompt:
            system_prompt = request.regenerate_prompt
            add_log("Используется кастомный промпт для перегенерации из настроек", "info")
        elif request.system_prompt:
            system_prompt = request.system_prompt
            add_log("Используется кастомный системный промпт из настроек (fallback)", "info")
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

        # Prepare user prompt - use custom template if provided
        if request.regenerate_template:
            # Replace placeholders in template
            user_prompt = request.regenerate_template.replace('{post}', request.post).replace('{feedback}', request.feedback)
            add_log("Используется кастомный шаблон для перегенерации из настроек", "info")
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
        raise HTTPException(status_code=500, detail=f"Error regenerating post: {str(e)}")

