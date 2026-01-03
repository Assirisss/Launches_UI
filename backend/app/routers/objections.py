"""Objections management router."""
import logging
import sys
import io
import uuid
import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from pypdf import PdfReader
from pydantic import BaseModel

from backend.app.core.dependencies import get_current_user

router = APIRouter(prefix="/objections", tags=["Objections"])

logger = logging.getLogger(__name__)


class ObjectionRequest(BaseModel):
    """Request model for objection processing."""
    objection: str
    system_prompt: Optional[str] = None
    user_prompt: Optional[str] = None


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
async def process_objection(request: ObjectionRequest, current_user: dict = Depends(get_current_user)):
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
        from backend.app.services.llm_service import LLMService, get_user_api_key

        objection_text = request.objection.strip()
        if not objection_text:
            raise HTTPException(status_code=400, detail="Objection text cannot be empty")

        logger.info(f"Processing objection: {objection_text[:100]}...")

        # Check if user has API key configured
        user_api_key = await get_user_api_key(current_user["id"])
        if not user_api_key:
            raise HTTPException(
                status_code=403,
                detail="API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ."
            )

        # Initialize services
        embedding_service = EmbeddingService()
        qdrant_service = QdrantService(collection_name="books_objections")
        llm_service = LLMService()
        llm_service.set_api_key(user_api_key)  # Use user's API key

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
        if not search_results:
            raise HTTPException(
                status_code=404,
                detail="Библиотека книг по возражениям пуста. Пожалуйста, сначала загрузите книги."
            )

        context_parts = []
        for i, result in enumerate(search_results, 1):
            context_parts.append(f"Источник {i} (из книги '{result.book_title}'):\n{result.text}")

        context = "\n\n".join(context_parts)

        # Use custom prompts from request or fallback to defaults
        # System prompt template
        default_system_prompt = """Ты - опытный эксперт по работе с возражениями продюсера, который помогает отрабатывать возражения экспертов.

Используй следующую информацию из библиотеки книг по возражениям для формулирования ответа:

{context}

Твоя задача:
1. Проанализировать возражение эксперта
2. Используя информацию из приведенных источников, сформулировать эффективный ответ
3. Ответ должен быть убедительным, профессиональным и учитывать психологию человека
4. Используй техники из источников, но адаптируй их под конкретную ситуацию
5. Будь конкретным и практичным

Формат ответа:
- Начни сразу с текста, который можно отправить эксперту
- Пиши от первого лица
- Используй дружелюбный, но профессиональный тон
- Длина ответа: 3-7 предложений"""

        default_user_prompt = """Возражение эксперта:
"{objection}"

Помоги мне сформулировать ответ на это возражение, используя информацию из предоставленных источников."""

        # Build prompts with context and objection
        system_prompt_template = request.system_prompt if request.system_prompt else default_system_prompt
        user_prompt_template = request.user_prompt if request.user_prompt else default_user_prompt

        # Replace placeholders
        system_prompt = system_prompt_template.replace("{context}", context)
        user_prompt = user_prompt_template.replace("{objection}", objection_text)

        # Generate response using LLM
        logger.info("Generating response using LLM...")
        response_text = await llm_service.generate_text(
            prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=0.7,
            max_tokens=1000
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
