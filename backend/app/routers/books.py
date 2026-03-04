"""Books management router for Qdrant vector database.

This router handles book upload, search, and management operations:
- Upload books from text or files (PDF, TXT, MD)
- Search using vector similarity
- List books and collections
- Delete books and collections
"""
import logging
import uuid
import io
import json
import asyncio
import concurrent.futures
from typing import Optional, List

from fastapi import APIRouter, UploadFile, File, HTTPException, Form, Depends
from pydantic import BaseModel, Field
from pypdf import PdfReader

from backend.app.models.document import SearchResult
from backend.app.services import ChunkingService, EmbeddingService, QdrantService
from backend.app.core.dependencies import get_current_user, get_current_active_admin

router = APIRouter(prefix="/books", tags=["Books"])
logger = logging.getLogger(__name__)

# Lazy service initialization
chunking_service = None
embedding_service = None
qdrant_service = None


def get_chunking_service() -> ChunkingService:
    """Get or create chunking service"""
    global chunking_service
    if chunking_service is None:
        chunking_service = ChunkingService(chunk_size=1024, overlap=50)
    return chunking_service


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


def extract_text_from_pdf(file_content: bytes) -> str:
    """
    Extract text from PDF file

    Args:
        file_content: PDF file content as bytes

    Returns:
        Extracted text from PDF
    """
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
    """
    Extract text from file based on file extension

    Args:
        file_content: File content as bytes
        filename: Original filename

    Returns:
        Extracted text
    """
    filename_lower = filename.lower()

    if filename_lower.endswith('.pdf'):
        return extract_text_from_pdf(file_content)
    elif filename_lower.endswith(('.txt', '.md', '.text')):
        try:
            return file_content.decode('utf-8')
        except UnicodeDecodeError:
            raise ValueError("File must be UTF-8 encoded text")
    else:
        # Try to decode as text for unknown extensions
        try:
            return file_content.decode('utf-8')
        except UnicodeDecodeError:
            raise ValueError(f"Unsupported file format: {filename}. Supported formats: PDF, TXT, MD")


# Models

class BookUploadRequest(BaseModel):
    """Request model for book upload"""
    title: str = Field(..., description="Book title")
    content: str = Field(..., description="Book text content")
    metadata: Optional[dict] = Field(default_factory=dict, description="Additional metadata")


class BookSearchRequest(BaseModel):
    """Request model for book search"""
    query: str = Field(..., description="Search query")
    limit: int = Field(10, ge=1, le=100, description="Maximum number of results")
    book_id: Optional[str] = Field(None, description="Filter by book ID")


# Endpoints

@router.post("/upload", response_model=dict)
async def upload_book(
    request: BookUploadRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Upload a book to Qdrant

    Processes the book by:
    1. Splitting into chunks (1024 tokens, 50 overlap)
    2. Generating embeddings via embedding API
    3. Storing in Qdrant
    """
    try:
        # Generate book ID
        book_id = str(uuid.uuid4())
        user_id = current_user["id"]

        # Get services
        chunking = get_chunking_service()
        embedding = get_embedding_service()
        qdrant = get_qdrant_service()

        # Split into chunks
        chunks = chunking.chunk_text(
            text=request.content,
            book_id=book_id,
            book_title=request.title,
            metadata=request.metadata,
        )

        if not chunks:
            raise HTTPException(status_code=400, detail="No chunks generated from text")

        # Generate embeddings for all chunks
        texts = [chunk.text for chunk in chunks]
        embeddings = await embedding.get_embeddings(texts)

        if len(embeddings) != len(chunks):
            raise HTTPException(status_code=500, detail="Embedding generation failed")

        # Insert into Qdrant with user_id
        inserted_ids = qdrant.insert_chunks(chunks, embeddings, user_id)

        return {
            "book_id": book_id,
            "title": request.title,
            "chunks_count": len(chunks),
            "inserted_count": len(inserted_ids),
            "message": "Book uploaded successfully"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error uploading book: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error uploading book")


@router.post("/upload-file")
async def upload_book_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    metadata: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload a book from file to Qdrant

    Supports:
    - PDF files (.pdf)
    - Text files (.txt, .md, .text)
    - Other text-based formats (will attempt UTF-8 decoding)
    """
    try:
        # Read file content
        content = await file.read()

        # Extract text based on file type
        text_content = extract_text_from_file(content, file.filename or "")

        if not text_content or not text_content.strip():
            raise HTTPException(status_code=400, detail="File appears to be empty or contains no extractable text")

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

        # Create upload request
        request = BookUploadRequest(
            title=book_title,
            content=text_content,
            metadata=book_metadata,
        )

        return await upload_book(request, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing file: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error processing file")


@router.post("/search", response_model=List[SearchResult])
async def search_books(
    request: BookSearchRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Search for similar content in books

    Uses vector similarity search in Qdrant
    """
    try:
        user_id = current_user["id"]

        # Get services
        embedding = get_embedding_service()
        qdrant = get_qdrant_service()

        # Generate embedding for query
        query_embedding = await embedding.get_embedding(request.query)

        if not query_embedding:
            raise HTTPException(status_code=500, detail="Failed to generate query embedding")

        # Search in Qdrant with user_id filter
        results = qdrant.search(
            query_vector=query_embedding,
            limit=request.limit,
            book_id=request.book_id,
            user_id=user_id,
        )

        return results
    except Exception as e:
        logger.error(f"Error searching books: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error searching books")


@router.get("/collections")
async def get_collections(current_user: dict = Depends(get_current_active_admin)):
    """Get list of all Qdrant collections (admin only)"""
    try:
        qdrant = get_qdrant_service()
        collections = qdrant.get_collections()
        return {"collections": collections}
    except Exception as e:
        logger.error(f"Error getting collections: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error getting collections")


@router.get("/collection/{collection_name}")
async def get_collection_info(collection_name: str, current_user: dict = Depends(get_current_active_admin)):
    """Get information about a specific collection (admin only)"""
    try:
        qdrant = get_qdrant_service()
        info = qdrant.get_collection_info(collection_name)
        return info
    except Exception as e:
        logger.error(f"Error getting collection info: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error getting collection info")


@router.get("/test")
async def test_books_endpoint():
    """Test endpoint to verify server is reachable"""
    logger.info("[test_books_endpoint] Test endpoint called")
    return {"status": "ok", "message": "Books endpoint is reachable"}


@router.get("/qdrant-status")
async def qdrant_status():
    """Check Qdrant connection status"""
    try:
        logger.info("Checking Qdrant connection status...")
        qdrant = get_qdrant_service()
        status = qdrant.test_connection()
        return status
    except Exception as e:
        logger.error(f"Error checking Qdrant status: {e}", exc_info=True)
        return {
            "status": "error",
            "error": "Failed to check Qdrant status"
        }


@router.get("/list")
async def list_books(
    collection_name: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """
    Get list of all books in Qdrant for current user

    Returns list of books with:
    - book_id: Unique book identifier
    - book_title: Book title
    - chunks_count: Number of chunks for this book
    """
    try:
        user_id = current_user["id"]
        logger.info(f"[list_books] Request received, collection_name: {collection_name}, user_id: {user_id}")
        qdrant = get_qdrant_service()
        logger.info(f"[list_books] Qdrant service obtained, calling get_books...")

        # Run in executor to prevent blocking
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            books = await loop.run_in_executor(
                executor,
                lambda: qdrant.get_books(collection_name, user_id)
            )

        logger.info(f"[list_books] get_books completed, returning {len(books)} books")
        return {"books": books}
    except Exception as e:
        logger.error(f"[list_books] Error getting books list: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error getting books list")


@router.delete("/collection/{collection_name}")
async def delete_collection(collection_name: str):
    """Delete a Qdrant collection"""
    try:
        qdrant = get_qdrant_service()
        deleted = qdrant.delete_collection(collection_name)
        if deleted:
            return {"message": f"Collection '{collection_name}' deleted successfully"}
        else:
            raise HTTPException(status_code=404, detail=f"Collection '{collection_name}' not found")
    except Exception as e:
        logger.error(f"Error deleting collection: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error deleting collection")


@router.delete("/{book_id}")
async def delete_book(
    book_id: str,
    collection_name: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete a book and all its chunks from Qdrant

    Args:
        book_id: Book ID to delete
        collection_name: Optional collection name (default: books_posts)
        current_user: Current authenticated user

    Returns:
        Success message with number of deleted chunks
    """
    try:
        user_id = current_user["id"]
        logger.info(f"[delete_book] Request received, book_id: {book_id}, user_id: {user_id}, collection_name: {collection_name}")

        qdrant = get_qdrant_service()

        # Verify book belongs to user before deleting
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            books = await loop.run_in_executor(
                executor,
                lambda: qdrant.get_books(collection_name, user_id)
            )

            # Check if book exists and belongs to user
            book_exists = any(book["book_id"] == book_id for book in books)
            if not book_exists:
                raise HTTPException(
                    status_code=404,
                    detail="Book not found or does not belong to you"
                )

            deleted_count = await loop.run_in_executor(
                executor,
                qdrant.delete_book_by_id,
                book_id,
                collection_name
            )

        logger.info(f"[delete_book] Book {book_id} deleted by user {user_id}, chunks removed: {deleted_count}")
        return {
            "message": f"Book {book_id} deleted successfully",
            "book_id": book_id,
            "deleted_chunks": deleted_count
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[delete_book] Error deleting book {book_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error deleting book")
