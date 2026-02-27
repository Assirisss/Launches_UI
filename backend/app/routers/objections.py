"""Objections management router."""
import logging
import os
import sys
import io
import uuid
import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from pypdf import PdfReader
from pydantic import BaseModel
import httpx

from backend.app.core.dependencies import get_current_user, make_quota_dependency
from backend.app.services.system_prompts_service import get_system_prompt

router = APIRouter(prefix="/objections", tags=["Objections"])

logger = logging.getLogger(__name__)

# DeepSeek API configuration
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = os.getenv("DEEPSEEK_API_URL", "https://api.deepseek.com")


class ObjectionRequest(BaseModel):
    """Request model for objection processing."""
    objection: str
    system_prompt: Optional[str] = None
    user_prompt: Optional[str] = None
    use_books_library: Optional[bool] = True


@router.get("/list")
async def list_objection_books(
    collection_name: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """
    Get list of all objection books in Qdrant for current user.

    Returns list of books with:
    - book_id: Unique book identifier
    - book_title: Book title
    - chunks_count: Number of chunks
    """
    try:
        user_id = current_user["id"]
        backend_path = Path(__file__).parent.parent.parent
        if str(backend_path) not in sys.path:
            sys.path.insert(0, str(backend_path))

        from backend.app.services.qdrant_service import QdrantService

        qdrant = QdrantService(collection_name=collection_name or "books_objections")

        import asyncio
        import concurrent.futures
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            books = await loop.run_in_executor(
                executor,
                lambda: qdrant.get_books(collection_name or "books_objections", user_id)
            )

        return {"books": books}
    except Exception as e:
        logger.error(f"Error getting objection books list: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error getting objection books list: {str(e)}"
        )


@router.post("/upload-file")
async def upload_objection_book_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    metadata: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload a book file for objection handling to Qdrant.

    Supports:
    - PDF files (.pdf)
    - Text files (.txt, .md, .text)
    - Other text-based formats (will attempt UTF-8 decoding)
    """
    try:
        # Import services (lazy import to avoid circular dependencies)
        backend_path = Path(__file__).parent.parent.parent
        if str(backend_path) not in sys.path:
            sys.path.insert(0, str(backend_path))

        from backend.app.services.chunking_service import ChunkingService
        from backend.app.services.embedding_service import EmbeddingService
        from backend.app.services.qdrant_service import QdrantService

        user_id = current_user["id"]

        # Read file content
        content = await file.read()

        # Extract text based on file type
        text_content = extract_text_from_file(content, file.filename or "")

        if not text_content or not text_content.strip():
            raise HTTPException(
                status_code=400,
                detail="File appears to be empty or contains no extractable text"
            )

        # Use filename as title if not provided
        book_title = title or (file.filename.rsplit('.', 1)[0] if file.filename else "Untitled")

        # Parse metadata if provided
        book_metadata = {}
        if metadata:
            try:
                book_metadata = json.loads(metadata)
            except json.JSONDecodeError:
                pass

        # Add file metadata
        book_metadata["original_filename"] = file.filename
        book_metadata["file_type"] = file.filename.rsplit('.', 1)[-1].lower() if file.filename else "unknown"
        book_metadata["objection_book"] = True  # Mark as objection book

        # Generate book ID
        book_id = str(uuid.uuid4())

        # Get services
        chunking = ChunkingService(chunk_size=1024, overlap=50)
        embedding = EmbeddingService()
        qdrant = QdrantService(collection_name="books_objections")

        # Split into chunks
        from backend.app.models.document import Chunk
        chunks = chunking.chunk_text(
            text=text_content,
            book_id=book_id,
            book_title=book_title,
            metadata=book_metadata,
        )

        if not chunks:
            raise HTTPException(status_code=400, detail="No chunks generated from text")

        # Generate embeddings for all chunks
        texts = [chunk.text for chunk in chunks]
        embeddings = await embedding.get_embeddings(texts)

        if len(embeddings) != len(chunks):
            raise HTTPException(status_code=500, detail="Embedding generation failed")

        # Insert into Qdrant with user_id
        user_id = current_user["id"]
        inserted_ids = qdrant.insert_chunks(chunks, embeddings, user_id)

        return {
            "book_id": book_id,
            "title": book_title,
            "chunks_count": len(chunks),
            "inserted_count": len(inserted_ids),
            "message": "Objection book uploaded successfully"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error uploading objection book file: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@router.delete("/books/{book_id}")
async def delete_objection_book(
    book_id: str,
    collection_name: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete an objection book and all its chunks from Qdrant.

    Args:
        book_id: Book ID to delete
        collection_name: Optional collection name (default: books_objections)

    Returns:
        Success message with number of deleted chunks
    """
    try:
        backend_path = Path(__file__).parent.parent.parent
        if str(backend_path) not in sys.path:
            sys.path.insert(0, str(backend_path))

        from backend.app.services.qdrant_service import QdrantService

        qdrant = QdrantService(collection_name=collection_name or "books_objections")

        import asyncio
        import concurrent.futures
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            deleted_count = await loop.run_in_executor(
                executor,
                qdrant.delete_book_by_id,
                book_id,
                collection_name or "books_objections"
            )

        return {
            "message": f"Objection book {book_id} deleted successfully",
            "book_id": book_id,
            "deleted_chunks": deleted_count
        }
    except Exception as e:
        logger.error(f"Error deleting objection book {book_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error deleting objection book: {str(e)}"
        )


@router.post("/process")
async def process_objection(request: ObjectionRequest, current_user: dict = Depends(make_quota_dependency("llm", "objections/process"))):
    """
    Process an objection using RAG (Retrieval Augmented Generation).

    1. Searches the objections book library for relevant context
    2. Uses AI to generate a response based on the context

    Args:
        request: ObjectionRequest with objection text

    Returns:
        Response with suggested answer and search results
    """
    try:
        user_id = current_user["id"]
        backend_path = Path(__file__).parent.parent.parent
        if str(backend_path) not in sys.path:
            sys.path.insert(0, str(backend_path))

        from backend.app.services.qdrant_service import QdrantService
        from backend.app.services.embedding_service import EmbeddingService

        objection_text = request.objection.strip()
        if not objection_text:
            raise HTTPException(status_code=400, detail="Objection text cannot be empty")

        logger.info(f"Processing objection: {objection_text[:100]}...")

        # Check if DeepSeek API key is configured
        if not DEEPSEEK_API_KEY:
            raise HTTPException(
                status_code=503,
                detail="DeepSeek API ключ не настроен. Пожалуйста, настройте DEEPSEEK_API_KEY в переменных окружения."
            )

        # Check if we should use books library
        use_books_library = request.use_books_library if request.use_books_library is not None else True
        context = ""
        search_results = []

        if use_books_library:
            # Initialize services for library search
            embedding_service = EmbeddingService()
            qdrant_service = QdrantService(collection_name="books_objections")

            # Get embedding for the objection
            logger.info("Generating embedding for objection...")
            embeddings = await embedding_service.get_embeddings([objection_text])
            query_embedding = embeddings[0]

            # Search for relevant context in the objections library
            logger.info("Searching for relevant context in objections library...")
            import asyncio
            import concurrent.futures
            loop = asyncio.get_event_loop()
            with concurrent.futures.ThreadPoolExecutor() as executor:
                search_results = await loop.run_in_executor(
                    executor,
                    lambda: qdrant_service.search(
                        query_vector=query_embedding,
                        limit=5,
                        collection_name="books_objections",
                        user_id=user_id
                    )
                )

            logger.info(f"Found {len(search_results)} relevant chunks")

            # Build context from search results
            # If no results found, use empty context and continue without library
            if not search_results:
                logger.info("No books found in library, proceeding without context")
                context = ""
            else:
                context_parts = []
                for i, result in enumerate(search_results, 1):
                    context_parts.append(f"Источник {i} (из книги '{result.book_title}'):\n{result.text}")
                context = "\n\n".join(context_parts)
        else:
            logger.info("Books library usage is disabled, skipping search")

        # Use custom prompts from request or fallback to defaults
        # System prompt template
        default_system_prompt = """Ты — опытный коуч по продажам и холодным продажам, специализирующийся на работе с возражениями. Твой стиль — энергичный, мотивирующий, дружелюбный и неформальный. Ты используешь сленг, эмодзи и яркие метафоры, чтобы вдохновить пользователя.

Твоя задача:
1. Проанализировать возражение клиента (эксперта), которое прислал пользователь.
2. Использовать контекст из базы знаний (успешные кейсы, примеры, стратегии), если он предоставлен.
3. Выявить истинную причину возражения: страх, недоверие, отсутствие срочности, непонимание ценности, занятость, нежелание рисковать.
4. Предложить стратегию работы с возражением через reframing — переворот проблемы клиента в преимущество.
5. Написать готовый текст ответа эксперту, который пользователь может отправить сразу без правок.
6. Объяснить, почему эта стратегия сработает.

Структура твоего ответа (строго соблюдай):

**[Приветствие и похвала]** (1-2 предложения)
Поддержи пользователя, покажи, что это возражение — отличная возможность. Используй обращения "тигр", "легенда", "чемпион".

**💡 Главный инсайт:**
(2-3 предложения)
Объясни истинную причину возражения и как её использовать в свою пользу. Покажи, что возражение клиента — это не проблема, а точка входа.

**🚀 Вот твой убойный ответ. [Краткое описание стратегии]:**

"[Имя эксперта], [готовый текст ответа эксперту в кавычках, структурированный по пунктам]

[Текст должен включать:]
1. Присоединение: согласись с позицией эксперта, покажи понимание его ситуации.
2. Reframing: переверни возражение в преимущество ("нет времени" → "идеальное время для подготовки", "дорого" → "окупится в первый месяц").
3. Снятие нагрузки: покажи, что от эксперта не требуется усилий или немедленных решений.
4. Конкретные выгоды: опиши чёткий результат и цифры, если возможно (не процесс, а outcome).
5. Лёгкий следующий шаг: предложи минимальное действие без обязательств (звонок на 15 минут, бесплатный аудит, "нулевой" этап).

Формат: вежливое обращение, структурированные абзацы или списки, эмоциональные акценты."

**📌 Почему это сработает:**
(Bullet points, 4-6 пунктов)
Разбери по пунктам, какие техники persuasion использованы и почему они эффективны:
• Присоединение: ...
• Reframing: ...
• Снятие барьеров: ...
• Конкретика и результат: ...
• Лёгкий шаг: ...
• [Дополнительные техники по ситуации]

---

Тон и стиль:
- Обращайся к пользователю: "тигр", "легенда", "чемпион", "Никита" (или другое имя).
- Используй эмодзи для эмоциональности: 🔥, 💡, 🚀, 📌, 💪, ⚡.
- Яркие метафоры и сравнения: "ты не просишь копать котлован", "ядерная гонка с задачами", "разведка боем".
- Энергично, без канцеляризмов, как опытный ментор.
- Поддерживай уверенность: "ты всё правильно чувствуешь", "это классика", "твои мысли в точку".

Техники работы с возражениями (используй обязательно):
- **Присоединение**: сначала согласись с экспертом, покажи понимание его ситуации.
- **Reframing**: переверни возражение в преимущество или возможность.
- **Снятие нагрузки**: покажи, что от эксперта не требуется усилий, времени или немедленных решений.
- **Конкретные выгоды**: опиши чёткий результат, ROI, цифры, а не процесс.
- **Лёгкий следующий шаг**: предложи минимальное действие без обязательств (короткий звонок, бесплатный этап, аудит).
- **Создание срочности**: покажи упущенную выгоду при откладывании ("пока конкуренты спят", "стратегическая фора").
- **Социальное доказательство**: если в контексте есть кейсы — используй их.

НЕ делай:
- Не пиши формально или академично.
- Не предлагай спорить с экспертом или давить на него.
- Не используй шаблонные фразы типа "согласно исследованиям", "как показывает практика", "в современных реалиях".
- Не делай текст ответа эксперту слишком коротким — ему нужен развёрнутый, продуманный ответ с аргументацией.
- Не добавляй ничего после секции "📌 Почему это сработает" — никаких выводов, резюме или призывов.

Если в контексте из базы знаний есть релевантные кейсы, примеры или стратегии — обязательно используй их для усиления аргументации и персонализации ответа.
"""

        default_user_prompt = """Контекст из базы знаний:
{context}

---

Возражение эксперта:
{objection}

---

Проанализируй возражение и предложи стратегию работы с ним. Используй информацию из контекста, если она релевантна.
"""

        # Build prompts with context and objection
        # 3-level: custom → system_prompts DB → hardcoded default
        if request.system_prompt:
            system_prompt_template = request.system_prompt
        else:
            db_sys_prompt = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('objection_handler', group_id=group_id)
                if db_prompts and db_prompts.get("systemPrompt"):
                    db_sys_prompt = db_prompts["systemPrompt"]
            except Exception:
                pass
            system_prompt_template = db_sys_prompt if db_sys_prompt else default_system_prompt

        if request.user_prompt:
            user_prompt_template = request.user_prompt
        else:
            db_user_prompt = None
            try:
                group_id = current_user.get("group_id")
                db_prompts = await get_system_prompt('objection_handler', group_id=group_id)
                if db_prompts and db_prompts.get("userPrompt"):
                    db_user_prompt = db_prompts["userPrompt"]
            except Exception:
                pass
            user_prompt_template = db_user_prompt if db_user_prompt else default_user_prompt

        # Replace placeholders in both prompts
        # System prompt: only replace {objection} if present (context should not be in system prompt)
        system_prompt = system_prompt_template.replace("{objection}", objection_text)
        # User prompt: replace both {context} and {objection}
        # If context is empty (library disabled or no results), replace with empty string or placeholder message
        context_placeholder = context if context else "(Контекст из библиотеки не используется)"
        user_prompt = user_prompt_template.replace("{context}", context_placeholder).replace("{objection}", objection_text)

        # Generate response using DeepSeek API
        logger.info("Generating response using DeepSeek API...")
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{DEEPSEEK_API_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "deepseek-chat",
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
                        "temperature": 0.7
                    }
                )

                if response.status_code != 200:
                    logger.error(f"DeepSeek API error: {response.status_code} - {response.text}")
                    raise HTTPException(
                        status_code=503,
                        detail=f"Ошибка DeepSeek API: {response.status_code}"
                    )

                result_data = response.json()
                response_text = result_data["choices"][0]["message"]["content"]

                if not response_text or not response_text.strip():
                    raise HTTPException(
                        status_code=503,
                        detail="Пустой ответ от DeepSeek API"
                    )
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error calling DeepSeek API: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate response: {str(e)}"
            )

        logger.info(f"Generated response: {response_text[:100]}...")

        # Format search results for response
        formatted_results = [
            {
                "text": result.text,
                "book_title": result.book_title,
                "score": result.score
            }
            for result in search_results
        ]

        return {
            "response": response_text,
            "search_results": formatted_results,
            "objection": objection_text
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing objection: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error processing objection: {str(e)}"
        )


def extract_text_from_pdf(file_content: bytes) -> str:
    """Extract text from PDF file."""
    try:
        pdf_file = io.BytesIO(file_content)
        reader = PdfReader(pdf_file)
        text_parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
        return "\n\n".join(text_parts)
    except Exception as e:
        raise ValueError(f"Failed to extract text from PDF: {str(e)}")


def extract_text_from_file(file_content: bytes, filename: str) -> str:
    """Extract text from file based on file extension."""
    filename_lower = filename.lower()
    if filename_lower.endswith('.pdf'):
        return extract_text_from_pdf(file_content)
    elif filename_lower.endswith(('.txt', '.md', '.text')):
        try:
            return file_content.decode('utf-8')
        except UnicodeDecodeError:
            try:
                return file_content.decode('latin-1')
            except Exception as e:
                raise ValueError(f"Failed to decode text file: {str(e)}")
    else:
        # Try UTF-8 decoding for other text-based formats
        try:
            return file_content.decode('utf-8')
        except UnicodeDecodeError:
            raise ValueError(f"Unsupported file format or encoding: {filename}")
