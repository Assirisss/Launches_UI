"""
Launches UI - FastAPI приложение для продюсеров запусков
"""
import os
import uuid
import io
import re
import logging
from typing import Optional, List, Dict
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, HTTPException, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
import httpx
from pypdf import PdfReader
from pathlib import Path

# Загрузить переменные из .env файла
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv не установлен, используем системные переменные окружения

# Setup logger
logger = logging.getLogger(__name__)

from services import ChunkingService, EmbeddingService, QdrantService
from services.llm_service import LLMService
from models.document import SearchResult

# Import experts router and service
import sys
backend_path = Path(__file__).parent

EXPERTS_AVAILABLE = False
experts_router = None
init_database = None
close_pool = None

OFFERS_AVAILABLE = False
offers_router = None
init_offers_table = None

GRAMMAR_AVAILABLE = False
grammar_router = None

try:
    # Add project root to path
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    
    # Check if asyncpg is available first
    import asyncpg
    
    # Import using backend.app path
    from backend.app.routers.experts import router as experts_router
    from backend.app.services.expert_service import init_database, close_pool
    EXPERTS_AVAILABLE = True
    logger.info("Experts module loaded successfully")
except ImportError as e:
    logger.warning(f"Experts module not available (ImportError): {e}")
    EXPERTS_AVAILABLE = False
except Exception as e:
    logger.error(f"Error loading experts module: {e}")
    import traceback
    traceback.print_exc()
    EXPERTS_AVAILABLE = False

try:
    # Import offers router and service
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    
    # Check if asyncpg is available (already checked above, but for clarity)
    import asyncpg
    
    from backend.app.routers.offers import router as offers_router
    from backend.app.services.offer_service import init_offers_table
    OFFERS_AVAILABLE = True
    logger.info("Offers module loaded successfully")
except ImportError as e:
    logger.warning(f"Offers module not available (ImportError): {e}")
    OFFERS_AVAILABLE = False
except Exception as e:
    logger.error(f"Error loading offers module: {e}")
    import traceback
    traceback.print_exc()
    OFFERS_AVAILABLE = False

try:
    # Import content plan router and service
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    
    # Check if asyncpg is available (already checked above, but for clarity)
    import asyncpg
    
    from backend.app.routers.content_plan import router as content_plan_router
    from backend.app.services.content_plan_service import init_content_plan_table
    CONTENT_PLAN_AVAILABLE = True
    logger.info("Content plan module loaded successfully")
except ImportError as e:
    logger.warning(f"Content plan module not available (ImportError): {e}")
    CONTENT_PLAN_AVAILABLE = False
except Exception as e:
    logger.error(f"Error loading content plan module: {e}")
    import traceback
    traceback.print_exc()
    CONTENT_PLAN_AVAILABLE = False

app = FastAPI(
    title="Launches UI",
    description="UI интерфейс для продюсеров запусков",
    version="0.1.0"
)

# Mount static files if they exist
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    # Mount assets directory on /assets for Vite build output
    assets_dir = static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")
    # Also mount static for other static files
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize experts database on startup (if available)
if EXPERTS_AVAILABLE and init_database:
    @app.on_event("startup")
    async def startup_experts():
        """Initialize experts database on startup."""
        try:
            await init_database()
            logger.info("Experts database initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize experts database: {e}")

    @app.on_event("shutdown")
    async def shutdown_experts():
        """Close database connections on shutdown."""
        if close_pool:
            try:
                await close_pool()
                logger.info("Experts database connections closed")
            except Exception as e:
                logger.error(f"Error closing database connections: {e}")

    # Include experts router
    app.include_router(experts_router, prefix="/api/v1")
    logger.info("Experts router registered at /api/v1/experts")

# Initialize offers database on startup (if available)
if OFFERS_AVAILABLE and init_offers_table:
    @app.on_event("startup")
    async def startup_offers():
        """Initialize offers database on startup."""
        try:
            await init_offers_table()
            logger.info("Offers database initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize offers database: {e}")

    # Include offers router
    app.include_router(offers_router, prefix="/api/v1")
    logger.info("Offers router registered at /api/v1/offers")

# Initialize content plan database on startup (if available)
if CONTENT_PLAN_AVAILABLE and init_content_plan_table:
    @app.on_event("startup")
    async def startup_content_plan():
        """Initialize content plan database on startup."""
        try:
            await init_content_plan_table()
            logger.info("Content plan database initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize content plan database: {e}")

    # Include content plan router
    app.include_router(content_plan_router, prefix="/api/v1")
    logger.info("Content plan router registered at /api/v1/content-plan")

# Try to import grammar router
try:
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    
    from backend.app.routers.grammar import router as grammar_router
    GRAMMAR_AVAILABLE = True
    logger.info("Grammar router loaded successfully")
except ImportError as e:
    logger.warning(f"Grammar router not available (ImportError): {e}")
    GRAMMAR_AVAILABLE = False
    grammar_router = None
except Exception as e:
    logger.error(f"Error loading grammar router: {e}")
    import traceback
    traceback.print_exc()
    GRAMMAR_AVAILABLE = False
    grammar_router = None

if GRAMMAR_AVAILABLE and grammar_router:
    # Include grammar router
    app.include_router(grammar_router, prefix="/api/v1")
    logger.info("Grammar router registered at /api/v1/grammar")

# URL LightRAG сервиса (из переменной окружения или по умолчанию)
LIGHTRAG_URL = os.getenv("LIGHTRAG_URL", "http://lightrag:9621")

# Initialize services (lazy initialization to avoid errors on startup)
chunking_service = None
embedding_service = None
qdrant_service = None
llm_service = None


def get_chunking_service() -> ChunkingService:
    """Get or create chunking service"""
    global chunking_service
    if chunking_service is None:
        chunking_service = ChunkingService(chunk_size=1024, overlap=50)
    return chunking_service


def get_embedding_service() -> EmbeddingService:
    """Get or create embedding service"""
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


@app.get("/")
async def root():
    """Serve React app or API info"""
    index_path = static_dir / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {
        "message": "Launches UI API",
        "version": "0.1.0",
        "lightrag_url": LIGHTRAG_URL
    }


@app.get("/health")
async def health():
    """
    Health check endpoint for Docker
    Returns 200 if service is healthy, even if dependencies are unavailable
    """
    try:
        # Проверяем доступность LightRAG
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{LIGHTRAG_URL}/health", timeout=5.0)
            lightrag_status = "healthy" if response.status_code == 200 else "unhealthy"
    except Exception as e:
        lightrag_status = f"error: {str(e)}"
    
    # Check PostgreSQL connection if experts module is available
    postgres_status = "not_configured"
    if EXPERTS_AVAILABLE:
        try:
            from backend.app.services.expert_service import get_pool
            pool = await get_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            postgres_status = "connected"
        except Exception as e:
            postgres_status = f"error: {str(e)}"
    
    return {
        "status": "healthy",
        "lightrag": lightrag_status,
        "postgres": postgres_status,
        "experts_available": EXPERTS_AVAILABLE
    }


@app.get("/lightrag/status")
async def lightrag_status():
    """Проверка статуса LightRAG"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{LIGHTRAG_URL}/health", timeout=5.0)
            return {
                "status": "connected",
                "lightrag_response": response.json() if response.status_code == 200 else None
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


# Books API endpoints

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


@app.post("/books/upload", response_model=dict)
async def upload_book(request: BookUploadRequest):
    """
    Upload a book to Qdrant
    
    Processes the book by:
    1. Splitting into chunks (1024 tokens, 50 overlap)
    2. Generating embeddings via Polza.AI
    3. Storing in Qdrant
    """
    try:
        # Generate book ID
        book_id = str(uuid.uuid4())
        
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
        
        # Insert into Qdrant
        inserted_ids = qdrant.insert_chunks(chunks, embeddings)
        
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
        raise HTTPException(status_code=500, detail=f"Error uploading book: {str(e)}")


@app.post("/books/upload-file")
async def upload_book_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    metadata: Optional[str] = Form(None),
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
        import json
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
        
        return await upload_book(request)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@app.post("/books/search", response_model=List[SearchResult])
async def search_books(request: BookSearchRequest):
    """
    Search for similar content in books
    
    Uses vector similarity search in Qdrant
    """
    try:
        # Get services
        embedding = get_embedding_service()
        qdrant = get_qdrant_service()
        
        # Generate embedding for query
        query_embedding = await embedding.get_embedding(request.query)
        
        if not query_embedding:
            raise HTTPException(status_code=500, detail="Failed to generate query embedding")
        
        # Search in Qdrant
        results = qdrant.search(
            query_vector=query_embedding,
            limit=request.limit,
            book_id=request.book_id,
        )
        
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error searching books: {str(e)}")


@app.get("/books/collections")
async def get_collections():
    """Get list of all Qdrant collections"""
    try:
        qdrant = get_qdrant_service()
        collections = qdrant.get_collections()
        return {"collections": collections}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting collections: {str(e)}")


@app.get("/books/collection/{collection_name}")
async def get_collection_info(collection_name: str):
    """Get information about a specific collection"""
    try:
        qdrant = get_qdrant_service()
        info = qdrant.get_collection_info(collection_name)
        return info
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting collection info: {str(e)}")


@app.get("/books/test")
async def test_books_endpoint():
    """Test endpoint to verify server is reachable"""
    import logging
    logger = logging.getLogger(__name__)
    logger.info("[test_books_endpoint] Test endpoint called")
    return {"status": "ok", "message": "Books endpoint is reachable"}

@app.get("/books/qdrant-status")
async def qdrant_status():
    """Check Qdrant connection status"""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("Checking Qdrant connection status...")
        qdrant = get_qdrant_service()
        status = qdrant.test_connection()
        return status
    except Exception as e:
        logger.error(f"Error checking Qdrant status: {str(e)}", exc_info=True)
        return {
            "status": "error",
            "error": str(e)
        }

@app.get("/books/list")
async def list_books(collection_name: Optional[str] = None):
    """
    Get list of all books in Qdrant
    
    Returns list of books with:
    - book_id: Unique book identifier
    - book_title: Book title
    - chunks_count: Number of chunks for this book
    """
    import logging
    import asyncio
    logger = logging.getLogger(__name__)
    
    try:
        logger.info(f"[list_books] Request received, collection_name: {collection_name}")
        qdrant = get_qdrant_service()
        logger.info(f"[list_books] Qdrant service obtained, calling get_books...")
        
        # Run in executor to prevent blocking
        import concurrent.futures
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            books = await loop.run_in_executor(executor, qdrant.get_books, collection_name)
        
        logger.info(f"[list_books] get_books completed, returning {len(books)} books")
        return {"books": books}
    except Exception as e:
        logger.error(f"[list_books] Error getting books list: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting books list: {str(e)}")


@app.delete("/books/collection/{collection_name}")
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
        raise HTTPException(status_code=500, detail=f"Error deleting collection: {str(e)}")


@app.delete("/books/{book_id}")
async def delete_book(book_id: str, collection_name: Optional[str] = None):
    """
    Delete a book and all its chunks from Qdrant
    
    Args:
        book_id: Book ID to delete
        collection_name: Optional collection name (default: books_posts)
    
    Returns:
        Success message with number of deleted chunks
    """
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        logger.info(f"[delete_book] Request received, book_id: {book_id}, collection_name: {collection_name}")
        qdrant = get_qdrant_service()
        
        # Run in executor to prevent blocking
        import concurrent.futures
        import asyncio
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            deleted_count = await loop.run_in_executor(
                executor, 
                qdrant.delete_book_by_id, 
                book_id, 
                collection_name
            )
        
        logger.info(f"[delete_book] Book {book_id} deleted, chunks removed: {deleted_count}")
        return {
            "message": f"Book {book_id} deleted successfully",
            "book_id": book_id,
            "deleted_chunks": deleted_count
        }
    except Exception as e:
        logger.error(f"[delete_book] Error deleting book {book_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error deleting book: {str(e)}")


# Offers Books API endpoints (библиотека книг для офферов)

@app.post("/offers/upload-file")
async def upload_offer_book_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    metadata: Optional[str] = Form(None),
):
    """
    Upload a book for offers to Qdrant collection 'books_offers'
    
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
        import json
        book_metadata = {}
        if metadata:
            try:
                book_metadata = json.loads(metadata)
            except json.JSONDecodeError:
                pass
        
        # Add file metadata
        book_metadata["original_filename"] = file.filename
        book_metadata["file_type"] = file.filename.rsplit('.', 1)[-1].lower() if file.filename else "unknown"
        
        # Generate book ID
        book_id = str(uuid.uuid4())
        
        # Get services
        chunking = get_chunking_service()
        embedding = get_embedding_service()
        qdrant = get_qdrant_service()
        
        # Split into chunks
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
        
        # Insert into Qdrant with collection name 'books_offers'
        inserted_ids = qdrant.insert_chunks(chunks, embeddings, collection_name="books_offers")
        
        return {
            "book_id": book_id,
            "title": book_title,
            "chunks_count": len(chunks),
            "inserted_count": len(inserted_ids),
            "message": "Offer book uploaded successfully"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@app.get("/offers/list")
async def list_offer_books(collection_name: Optional[str] = None):
    """
    Get list of all offer books in Qdrant collection 'books_offers'
    
    Returns list of books with:
    - book_id: Unique book identifier
    - book_title: Book title
    - chunks_count: Number of chunks for this book
    """
    import logging
    import asyncio
    logger = logging.getLogger(__name__)
    
    try:
        logger.info(f"[list_offer_books] Request received, collection_name: {collection_name or 'books_offers'}")
        qdrant = get_qdrant_service()
        logger.info(f"[list_offer_books] Qdrant service obtained, calling get_books...")
        
        # Use 'books_offers' collection by default
        collection = collection_name or "books_offers"
        
        # Run in executor to prevent blocking
        import concurrent.futures
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            books = await loop.run_in_executor(executor, qdrant.get_books, collection)
        
        logger.info(f"[list_offer_books] get_books completed, returning {len(books)} books")
        return {"books": books}
    except Exception as e:
        logger.error(f"[list_offer_books] Error getting books list: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting offer books list: {str(e)}")


@app.delete("/offers/{book_id}")
async def delete_offer_book(book_id: str, collection_name: Optional[str] = None):
    """
    Delete an offer book and all its chunks from Qdrant collection 'books_offers'
    
    Args:
        book_id: Book ID to delete
        collection_name: Optional collection name (default: books_offers)
    
    Returns:
        Success message with number of deleted chunks
    """
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        collection = collection_name or "books_offers"
        logger.info(f"[delete_offer_book] Request received, book_id: {book_id}, collection_name: {collection}")
        qdrant = get_qdrant_service()
        
        # Run in executor to prevent blocking
        import concurrent.futures
        import asyncio
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            deleted_count = await loop.run_in_executor(
                executor, 
                qdrant.delete_book_by_id, 
                book_id, 
                collection
            )
        
        logger.info(f"[delete_offer_book] Book {book_id} deleted, chunks removed: {deleted_count}")
        return {
            "message": f"Offer book {book_id} deleted successfully",
            "book_id": book_id,
            "deleted_chunks": deleted_count
        }
    except Exception as e:
        logger.error(f"[delete_offer_book] Error deleting offer book {book_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error deleting offer book: {str(e)}")


# LightRAG proxy endpoints - через /api/v1/lightrag для совместимости с новой структурой
@app.get("/api/v1/lightrag/{path:path}")
@app.post("/api/v1/lightrag/{path:path}")
@app.put("/api/v1/lightrag/{path:path}")
@app.delete("/api/v1/lightrag/{path:path}")
@app.patch("/api/v1/lightrag/{path:path}")
@app.options("/api/v1/lightrag/{path:path}")
@app.head("/api/v1/lightrag/{path:path}")
async def proxy_lightrag_api_v1(request: Request, path: str):
    """Proxy requests to LightRAG API through /api/v1/lightrag"""
    # Если path пустой, это корневой запрос - перенаправляем на /webui
    if not path or path == "":
        path = "webui/"
    
    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        try:
            target_url = f"{LIGHTRAG_URL}/{path}"
            # DELETE также может иметь body (например, для удаления документов)
            body = await request.body() if request.method in ["POST", "PUT", "PATCH", "DELETE"] else None
            response = await client.request(
                method=request.method,
                url=target_url,
                params=dict(request.query_params),
                content=body,
                headers={k: v for k, v in request.headers.items() if k.lower() not in ["host", "content-length", "connection"]},
            )
            
            # Prepare response headers
            response_headers = dict(response.headers)
            response_headers.pop("content-encoding", None)
            response_headers.pop("transfer-encoding", None)
            response_headers.pop("connection", None)
            
            # Получаем правильный Content-Type из ответа LightRAG
            content_type = response.headers.get("content-type", "application/octet-stream")
            
            # Убеждаемся, что для .js файлов Content-Type правильный
            if path.endswith('.js') or path.endswith('.mjs'):
                content_type = "application/javascript"
            elif path.endswith('.css'):
                content_type = "text/css"
            elif path.endswith('.json'):
                content_type = "application/json"
            
            # Устанавливаем Content-Type в заголовках явно
            response_headers["content-type"] = content_type
            
            return StreamingResponse(
                iter([response.content]),
                status_code=response.status_code,
                headers=response_headers,
                media_type=content_type,  # Используем правильный Content-Type
            )
        except httpx.ConnectError:
            raise HTTPException(status_code=503, detail="LightRAG server is not available")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")

# Проксирование для /webui/ - статические файлы LightRAG WebUI
@app.get("/webui/{path:path}")
@app.head("/webui/{path:path}")
@app.get("/webui")
@app.head("/webui")
async def proxy_webui(request: Request, path: str = ""):
    """Proxy requests to LightRAG WebUI static files"""
    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        try:
            # Если path пустой, это запрос к /webui - перенаправляем на /webui/
            if not path:
                target_url = f"{LIGHTRAG_URL}/webui/"
            else:
                target_url = f"{LIGHTRAG_URL}/webui/{path}"
            
            response = await client.request(
                method=request.method,
                url=target_url,
                params=dict(request.query_params),
                headers={k: v for k, v in request.headers.items() if k.lower() not in ["host", "content-length", "connection"]},
            )
            
            # Prepare response headers - сохраняем оригинальный Content-Type
            response_headers = dict(response.headers)
            response_headers.pop("content-encoding", None)
            response_headers.pop("transfer-encoding", None)
            response_headers.pop("connection", None)
            
            # Получаем правильный Content-Type из ответа LightRAG
            content_type = response.headers.get("content-type", "application/octet-stream")
            
            # Убеждаемся, что для .js файлов Content-Type правильный
            if path.endswith('.js'):
                content_type = "application/javascript"
            elif path.endswith('.mjs'):
                content_type = "application/javascript"
            elif path.endswith('.css'):
                content_type = "text/css"
            elif path.endswith('.json'):
                content_type = "application/json"
            
            # Устанавливаем Content-Type в заголовках явно
            response_headers["content-type"] = content_type
            
            return StreamingResponse(
                iter([response.content]),
                status_code=response.status_code,
                headers=response_headers,
                media_type=content_type,  # Используем правильный Content-Type
            )
        except httpx.ConnectError:
            raise HTTPException(status_code=503, detail="LightRAG server is not available")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")

# Старые endpoints для обратной совместимости (если нужно)
@app.get("/documents/{path:path}")
@app.post("/documents/{path:path}")
@app.put("/documents/{path:path}")
@app.delete("/documents/{path:path}")
@app.patch("/documents/{path:path}")
async def proxy_lightrag_documents(request: Request, path: str):
    """Proxy requests to LightRAG documents API (legacy endpoint)"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            target_url = f"{LIGHTRAG_URL}/documents/{path}"
            body = await request.body() if request.method in ["POST", "PUT", "PATCH", "DELETE"] else None
            response = await client.request(
                method=request.method,
                url=target_url,
                params=dict(request.query_params),
                content=body,
                headers={k: v for k, v in request.headers.items() if k.lower() not in ["host", "content-length"]},
            )
            return StreamingResponse(
                iter([response.content]),
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.headers.get("content-type", "application/json"),
            )
        except httpx.ConnectError:
            raise HTTPException(status_code=503, detail="LightRAG server is not available")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")


@app.get("/graphs")
async def proxy_lightrag_graphs(request: Request):
    """Proxy requests to LightRAG graphs API (legacy endpoint)"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            target_url = f"{LIGHTRAG_URL}/graphs"
            response = await client.request(
                method=request.method,
                url=target_url,
                params=dict(request.query_params),
                headers={k: v for k, v in request.headers.items() if k.lower() not in ["host", "content-length"]},
            )
            return StreamingResponse(
                iter([response.content]),
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.headers.get("content-type", "application/json"),
            )
        except httpx.ConnectError:
            raise HTTPException(status_code=503, detail="LightRAG server is not available")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")


@app.get("/graph/{path:path}")
@app.post("/graph/{path:path}")
async def proxy_lightrag_graph(request: Request, path: str):
    """Proxy requests to LightRAG graph API (legacy endpoint)"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            target_url = f"{LIGHTRAG_URL}/graph/{path}"
            body = await request.body() if request.method in ["POST", "PUT", "PATCH", "DELETE"] else None
            response = await client.request(
                method=request.method,
                url=target_url,
                params=dict(request.query_params),
                content=body,
                headers={k: v for k, v in request.headers.items() if k.lower() not in ["host", "content-length"]},
            )
            return StreamingResponse(
                iter([response.content]),
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.headers.get("content-type", "application/json"),
            )
        except httpx.ConnectError:
            raise HTTPException(status_code=503, detail="LightRAG server is not available")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")


# Posts API endpoints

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


@app.post("/api/v1/posts/generate", response_model=PostGenerateResponse)
async def generate_post(request: PostGenerateRequest):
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
                embedding = get_embedding_service()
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
                            collection_name=collection_name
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
        
        # Step 2: Generate post using LLM
        add_log("Генерация поста с помощью LLM...", "info")
        
        llm = get_llm_service()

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
            system_prompt = """Ты копирайтер для Telegram. Пиши посты до 1024 символов.

ВАЖНО: Используй техники и рекомендации из раздела "ТЕХНИКИ И ТЕОРИЯ НАПИСАНИЯ ПОСТОВ" при создании поста. Эти техники проверены и должны быть применены в твоей работе.

ФОРМАТ:
- *жирный* для ключевых слов (2-3 на пост)
- Эмодзи: 🎯 💡 ✨ ⚡ (2-3 на пост)
- 3 абзаца: заголовок, основная мысль, вывод

ПРИМЕР:
🎯 *Заголовок поста*

Первый абзац с **ключевым словом** и контекстом.

💡 Вывод с призывом к действию."""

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
            
            user_prompt = f"""Тема: {request.topic}{meaning_part}

Информация:
{context_limited}

ВАЖНО: В разделе "ТЕХНИКИ И ТЕОРИЯ НАПИСАНИЯ ПОСТОВ" содержатся проверенные техники и рекомендации. Обязательно используй их при написании поста.

Напиши пост для Telegram (до 1024 символов) с эмодзи и *жирным* выделением, применяя техники из книг."""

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
        
        # Step 3: Return post as-is from LLM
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


@app.post("/api/v1/posts/regenerate", response_model=PostGenerateResponse)
async def regenerate_post(request: PostRegenerateRequest):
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
        add_log("Начало перегенерации поста", "info")
        add_log(f"Длина текущего поста: {len(request.post)} символов", "info")
        add_log(f"Пожелания: '{request.feedback}'", "info")
        if request.model:
            add_log(f"Выбранная модель: {request.model}", "info")
        
        # Get LLM service
        llm = get_llm_service()
        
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
            system_prompt = """Ты эксперт по написанию постов для Telegram. 
Твоя задача - переписать пост с учетом пожеланий пользователя, сохраняя суть и улучшая его.

Важные требования:
- Используй Telegram форматирование: *жирный*, _курсив_, `код`, [ссылка](url)
- Сохраняй структуру и основную идею поста
- Учитывай все пожелания пользователя
- Пост должен быть интересным и цепляющим
- Длина поста должна быть оптимальной для Telegram"""
            add_log("Используется стандартный системный промпт для перегенерации", "info")
        
        # Prepare user prompt - use custom template if provided
        if request.regenerate_template:
            # Replace placeholders in template
            user_prompt = request.regenerate_template.replace('{post}', request.post).replace('{feedback}', request.feedback)
            add_log("Используется кастомный шаблон для перегенерации из настроек", "info")
        else:
            # Default template
            user_prompt = f"""Перепиши следующий пост с учетом пожеланий пользователя:

ТЕКУЩИЙ ПОСТ:
{request.post}

ПОЖЕЛАНИЯ ПОЛЬЗОВАТЕЛЯ:
{request.feedback}

Перепиши пост, учитывая все пожелания, но сохраняя основную суть и структуру. Используй Telegram форматирование."""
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


# Audio Transcription API endpoints

@app.post("/api/v1/transcribe/split")
async def split_audio_file(file: UploadFile = File(...), chunk_duration: int = 1200):
    """
    Split audio file into chunks using ffmpeg
    
    Args:
        file: Audio file to split
        chunk_duration: Duration of each chunk in seconds (default: 1200 = 20 minutes)
    
    Returns:
        List of chunk file paths
    """
    import tempfile
    import os as os_module
    import subprocess
    import shutil
    
    # Validate file type
    allowed_extensions = {'.mp3', '.wav', '.ogg', '.m4a', '.webm', '.mp4', '.mpeg', '.mpga'}
    file_ext = os_module.path.splitext(file.filename)[1].lower() if file.filename else ''
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format: {file_ext}. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Create temporary directory for chunks
    temp_dir = tempfile.mkdtemp()
    input_file = os_module.path.join(temp_dir, f"input{file_ext}")
    
    try:
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"Splitting file: {file.filename}, size: {file.size if hasattr(file, 'size') else 'unknown'}")
        
        # Save uploaded file
        content = await file.read()
        logger.info(f"File content read: {len(content)} bytes")
        with open(input_file, 'wb') as f:
            f.write(content)
        logger.info(f"Input file saved to: {input_file}")
        
        # Adaptive splitting: try different durations
        # Threshold for checking chunk size (8MB)
        size_threshold_mb = 8
        size_threshold_bytes = size_threshold_mb * 1024 * 1024
        
        # Try durations in order: 30 min, 20 min, 15 min
        durations_to_try = [1800, 1200, 900] if chunk_duration is None else [chunk_duration]
        final_chunks_data = []
        final_duration = None
        
        for duration in durations_to_try:
            logger.info(f"Trying to split with duration: {duration} seconds ({duration // 60} minutes)")
            
            # Clean up previous chunks if any
            for old_chunk in os_module.listdir(temp_dir):
                if old_chunk.startswith('chunk_') and old_chunk.endswith(file_ext):
                    os_module.remove(os_module.path.join(temp_dir, old_chunk))
            
            output_pattern = os_module.path.join(temp_dir, f"chunk_%03d{file_ext}")
            
            # Use ffmpeg to split the file
            cmd = [
                'ffmpeg',
                '-i', input_file,
                '-f', 'segment',
                '-segment_time', str(duration),
                '-c', 'copy',
                '-reset_timestamps', '1',
                '-avoid_negative_ts', 'make_zero',
                output_pattern
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode != 0:
                logger.error(f"FFmpeg stderr: {result.stderr}")
                logger.error(f"FFmpeg stdout: {result.stdout}")
                raise HTTPException(
                    status_code=500,
                    detail=f"FFmpeg error: {result.stderr[:500]}"
                )
            
            # Find all created chunks
            chunk_files = []
            chunk_index = 0
            while True:
                chunk_file = os_module.path.join(temp_dir, f"chunk_{chunk_index:03d}{file_ext}")
                if os_module.path.exists(chunk_file):
                    chunk_files.append(chunk_file)
                    chunk_index += 1
                else:
                    break
            
            if not chunk_files:
                raise HTTPException(
                    status_code=500,
                    detail="No chunks were created"
                )
            
            # Check sizes of all chunks
            chunks_data = []
            has_oversized_chunks = False
            max_chunk_size_mb = 8  # Final limit for Polza.AI: 8MB
            max_chunk_size_bytes = max_chunk_size_mb * 1024 * 1024
            
            for idx, chunk_file in enumerate(chunk_files):
                with open(chunk_file, 'rb') as f:
                    chunk_content = f.read()
                    chunk_size_mb = len(chunk_content) / 1024 / 1024
                    
                    # Check if chunk exceeds threshold (8MB) for adaptive splitting
                    if len(chunk_content) > size_threshold_bytes:
                        has_oversized_chunks = True
                        logger.warning(f"Chunk {idx + 1} exceeds threshold: {chunk_size_mb:.2f} MB (threshold: {size_threshold_mb} MB)")
                    
                    # Check final limit (8MB)
                    if len(chunk_content) > max_chunk_size_bytes:
                        logger.error(f"Chunk {idx + 1} is too large: {chunk_size_mb:.2f} MB (max: {max_chunk_size_mb} MB)")
                        logger.warning(f"Skipping chunk {idx + 1} as it exceeds the maximum size")
                        continue
                    
                    import base64
                    chunks_data.append({
                        "index": idx + 1,
                        "size": len(chunk_content),
                        "data": base64.b64encode(chunk_content).decode('utf-8'),
                        "extension": file_ext
                    })
            
            # If no oversized chunks, use this result
            if not has_oversized_chunks:
                logger.info(f"All chunks are under {size_threshold_mb}MB with duration {duration}s. Using this split.")
                final_chunks_data = chunks_data
                final_duration = duration
                break
            else:
                # Try next smaller duration
                logger.info(f"Some chunks exceed {size_threshold_mb}MB with duration {duration}s. Trying smaller duration...")
                if duration == durations_to_try[-1]:
                    # Last duration, use what we have
                    logger.warning(f"Using chunks from last duration ({duration}s) even though some exceed threshold")
                    final_chunks_data = chunks_data
                    final_duration = duration
                    break
        
        if not final_chunks_data:
            raise HTTPException(
                status_code=500,
                detail="Failed to create valid chunks"
            )
        
        return {
            "chunks": final_chunks_data,
            "total_chunks": len(final_chunks_data),
            "chunk_duration": final_duration
        }
    
    except subprocess.TimeoutExpired:
        logger.error("FFmpeg operation timed out")
        raise HTTPException(status_code=504, detail="FFmpeg operation timed out")
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Error splitting file: {str(e)}\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Error splitting file: {str(e)}")
    finally:
        # Cleanup
        if os_module.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


async def transcribe_large_audio_auto_split(file: UploadFile, content: bytes, file_ext: str):
    """
    Automatically split large audio file and transcribe each chunk, then combine results.
    
    Tries different chunk durations: 30 min, 20 min, 15 min, 10 min
    Checks that each chunk is <= 9MB before transcribing.
    """
    import tempfile
    import os as os_module
    import subprocess
    import shutil
    import base64
    import logging
    import httpx
    
    logger = logging.getLogger(__name__)
    
    # Create temporary directory for processing
    temp_dir = tempfile.mkdtemp()
    input_file = os_module.path.join(temp_dir, f"input{file_ext}")
    
    try:
        # Save uploaded file
        with open(input_file, 'wb') as f:
            f.write(content)
        logger.info(f"Input file saved to: {temp_dir}")
        
        # Try different chunk durations: 30 min, 20 min, 15 min, 10 min, 5 min, 3 min
        durations_to_try = [1800, 1200, 900, 600, 300, 180]  # 30, 20, 15, 10, 5, 3 minutes in seconds
        max_chunk_size_bytes = 9 * 1024 * 1024  # 9MB limit
        
        final_chunks = []
        final_duration = None
        
        for duration in durations_to_try:
            logger.info(f"Trying to split with duration: {duration} seconds ({duration // 60} minutes)")
            
            # Clean up previous chunks if any
            for old_chunk in os_module.listdir(temp_dir):
                if old_chunk.startswith('chunk_') and old_chunk.endswith(file_ext):
                    os_module.remove(os_module.path.join(temp_dir, old_chunk))
            
            output_pattern = os_module.path.join(temp_dir, f"chunk_%03d{file_ext}")
            
            # Use ffmpeg to split the file
            cmd = [
                'ffmpeg',
                '-i', input_file,
                '-f', 'segment',
                '-segment_time', str(duration),
                '-c', 'copy',
                '-reset_timestamps', '1',
                '-avoid_negative_ts', 'make_zero',
                output_pattern
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode != 0:
                logger.error(f"FFmpeg stderr: {result.stderr}")
                logger.error(f"FFmpeg stdout: {result.stdout}")
                raise HTTPException(
                    status_code=500,
                    detail=f"FFmpeg error: {result.stderr[:500]}"
                )
            
            # Find all created chunks
            chunk_files = []
            chunk_index = 0
            while True:
                chunk_file = os_module.path.join(temp_dir, f"chunk_{chunk_index:03d}{file_ext}")
                if os_module.path.exists(chunk_file):
                    chunk_files.append(chunk_file)
                    chunk_index += 1
                else:
                    break
            
            if not chunk_files:
                raise HTTPException(
                    status_code=500,
                    detail="No chunks were created"
                )
            
            # Check sizes of all chunks
            chunks_data = []
            has_oversized_chunks = False
            
            for idx, chunk_file in enumerate(chunk_files):
                with open(chunk_file, 'rb') as f:
                    chunk_content = f.read()
                    chunk_size_mb = len(chunk_content) / 1024 / 1024
                    
                    # Check if chunk exceeds 9MB limit
                    if len(chunk_content) > max_chunk_size_bytes:
                        has_oversized_chunks = True
                        logger.warning(f"Chunk {idx + 1} exceeds 9MB limit: {chunk_size_mb:.2f} MB")
                        # Don't break - continue checking other chunks, but mark that we have oversized chunks
                        # We'll only add chunks that are <= 9MB
                        continue
                    
                    chunks_data.append({
                        "index": idx + 1,
                        "file_path": chunk_file,
                        "size": len(chunk_content),
                        "size_mb": chunk_size_mb
                    })
            
            # If no oversized chunks, use this result
            if not has_oversized_chunks and chunks_data:
                logger.info(f"All chunks are under 9MB with duration {duration}s ({duration // 60} min). Using this split.")
                final_chunks = chunks_data
                final_duration = duration
                break
            elif chunks_data:
                # We have some valid chunks, but some are oversized
                # If this is the last duration, use what we have
                if duration == durations_to_try[-1]:
                    logger.warning(f"Even with smallest duration ({duration // 60} min), some chunks exceed 9MB. Using {len(chunks_data)} valid chunks.")
                    final_chunks = chunks_data
                    final_duration = duration
                    break
                else:
                    # Try next smaller duration
                    logger.info(f"Some chunks exceed 9MB with duration {duration}s ({duration // 60} min). Trying smaller duration...")
            else:
                # No valid chunks at all with this duration
                if duration == durations_to_try[-1]:
                    # Last duration and no valid chunks - this is a problem
                    logger.error(f"Even with smallest duration ({duration // 60} min), no chunks are under 9MB.")
                    raise HTTPException(
                        status_code=400,
                        detail=f"Не удалось разбить файл на части размером менее 9MB. Даже при длительности {duration // 60} минут части слишком большие. Попробуйте сжать аудио файл или использовать более короткую запись."
                    )
                else:
                    logger.info(f"No valid chunks with duration {duration}s ({duration // 60} min). Trying smaller duration...")
        
        if not final_chunks:
            raise HTTPException(
                status_code=500,
                detail="Не удалось создать валидные части файла. Возможно, файл слишком большой или имеет очень высокий битрейт. Попробуйте сжать аудио файл."
            )
        
        logger.info(f"Split file into {len(final_chunks)} chunks with duration {final_duration // 60} minutes")
        
        # Now transcribe each chunk
        api_key = os_module.getenv("POLZA_AI_API_KEY", "")
        if not api_key:
            raise HTTPException(status_code=500, detail="Polza.AI API key not configured")
        
        # Determine MIME type
        mime_types = {
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
            '.ogg': 'audio/ogg',
            '.m4a': 'audio/m4a',
            '.webm': 'audio/webm',
            '.mp4': 'video/mp4',
            '.mpeg': 'audio/mpeg',
            '.mpga': 'audio/mpeg',
        }
        mime_type = mime_types.get(file_ext, 'audio/mpeg')
        
        all_transcriptions = []
        all_segments = []
        total_duration = 0
        
        timeout = httpx.Timeout(300.0, connect=30.0, read=300.0, write=300.0, pool=30.0)
        async with httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)) as client:
            for chunk_info in final_chunks:
                chunk_index = chunk_info["index"]
                chunk_file = chunk_info["file_path"]
                logger.info(f"Transcribing chunk {chunk_index}/{len(final_chunks)} ({chunk_info['size_mb']:.2f} MB)...")
                
                # Read chunk content
                with open(chunk_file, 'rb') as f:
                    chunk_content = f.read()
                
                # Prepare for transcription
                base64_chunk = base64.b64encode(chunk_content).decode('utf-8')
                chunk_data_uri = f"data:{mime_type};base64,{base64_chunk}"
                
                payload = {
                    "model": "whisper-1",
                    "file": chunk_data_uri,
                    "language": "ru",
                }
                
                # Transcribe chunk
                max_retries = 3
                retry_delay = 2.0
                response = None
                
                for attempt in range(max_retries):
                    try:
                        response = await client.post(
                            "https://api.polza.ai/api/v1/audio/transcriptions",
                            headers={
                                "Authorization": f"Bearer {api_key}",
                                "Content-Type": "application/json",
                            },
                            json=payload,
                        )
                        break
                    except (httpx.ReadError, httpx.ConnectError, httpx.NetworkError) as e:
                        if attempt < max_retries - 1:
                            logger.warning(f"Network error on chunk {chunk_index}, attempt {attempt + 1}: {str(e)}. Retrying...")
                            import asyncio
                            await asyncio.sleep(retry_delay)
                            retry_delay *= 2
                        else:
                            raise HTTPException(
                                status_code=503,
                                detail=f"Не удалось транскрибировать часть {chunk_index} после {max_retries} попыток"
                            )
                    except httpx.TimeoutException:
                        raise HTTPException(
                            status_code=504,
                            detail=f"Таймаут при транскрибации части {chunk_index}"
                        )
                    except httpx.HTTPStatusError as e:
                        logger.error(f"HTTP error for chunk {chunk_index}: {e.response.status_code}, {e.response.text}")
                        try:
                            error_json = e.response.json()
                            error_message = error_json.get("error", {}).get("message", e.response.text)
                            raise HTTPException(
                                status_code=e.response.status_code,
                                detail=f"Ошибка при транскрибации части {chunk_index}: {error_message}"
                            )
                        except:
                            raise HTTPException(
                                status_code=e.response.status_code,
                                detail=f"Ошибка при транскрибации части {chunk_index}: {e.response.text}"
                            )
                
                if response is None or response.status_code not in (200, 201):
                    raise HTTPException(
                        status_code=500,
                        detail=f"Не удалось транскрибировать часть {chunk_index}"
                    )
                
                result = response.json()
                chunk_text = result.get("text", "")
                
                if chunk_text:
                    all_transcriptions.append(chunk_text)
                    # Adjust segment timestamps if available
                    segments = result.get("segments", [])
                    if segments:
                        # Adjust timestamps based on chunk position
                        chunk_offset = (chunk_index - 1) * final_duration
                        for segment in segments:
                            if "start" in segment:
                                segment["start"] += chunk_offset
                            if "end" in segment:
                                segment["end"] += chunk_offset
                        all_segments.extend(segments)
                    
                    if result.get("duration"):
                        total_duration += result.get("duration", 0)
                    
                    logger.info(f"Chunk {chunk_index}/{len(final_chunks)} transcribed successfully ({len(chunk_text)} chars)")
                else:
                    logger.warning(f"Chunk {chunk_index} returned empty transcription")
        
        # Combine all transcriptions
        combined_text = "\n\n".join(all_transcriptions)
        logger.info(f"All chunks transcribed. Total length: {len(combined_text)} characters, {len(final_chunks)} chunks")
        
        return {
            "transcription": combined_text,
            "language": "ru",
            "duration": total_duration if total_duration > 0 else None,
            "segments": all_segments if all_segments else [],
            "chunks_count": len(final_chunks),
            "chunk_duration_minutes": final_duration // 60,
            "auto_split": True
        }
    
    except subprocess.TimeoutExpired:
        logger.error("FFmpeg operation timed out")
        raise HTTPException(status_code=504, detail="Операция разбиения файла превысила время ожидания")
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Error in auto-split transcription: {str(e)}\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Ошибка при автоматическом разбиении и транскрибации: {str(e)}")
    finally:
        # Cleanup
        if os_module.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


@app.post("/api/v1/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    """
    Transcribe audio file using Whisper API via Polza.AI
    
    Supported formats: MP3, WAV, OGG, M4A, WEBM, MP4
    Files larger than 9MB are automatically split into chunks (30, 20, 15, or 10 minutes)
    """
    import base64
    import os as os_module
    import logging
    
    logger = logging.getLogger(__name__)
    
    # Validate file type
    allowed_extensions = {'.mp3', '.wav', '.ogg', '.m4a', '.webm', '.mp4', '.mpeg', '.mpga'}
    file_ext = os_module.path.splitext(file.filename)[1].lower() if file.filename else ''
    
    # If no extension in filename, try to detect from content type
    if not file_ext and hasattr(file, 'content_type') and file.content_type:
        # Map content types to extensions
        content_type_map = {
            'audio/mpeg': '.mp3',
            'audio/mp3': '.mp3',
            'audio/wav': '.wav',
            'audio/x-wav': '.wav',
            'audio/ogg': '.ogg',
            'audio/m4a': '.m4a',
            'audio/x-m4a': '.m4a',
            'audio/webm': '.webm',
            'video/mp4': '.mp4',
            'audio/mp4': '.mp4',
        }
        file_ext = content_type_map.get(file.content_type, '')
    
    # If still no extension, default to .mp3 for chunks
    if not file_ext:
        is_chunk = file.filename and ('chunk' in file.filename.lower() or 'part' in file.filename.lower())
        if is_chunk:
            file_ext = '.mp3'  # Default for chunks
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"No file extension found, defaulting to .mp3 for chunk: {file.filename}")
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file format: {file_ext or 'unknown'}. Allowed: {', '.join(allowed_extensions)}. Filename: {file.filename}"
        )
    
    # Read file content
    content = await file.read()
    
    if not content or len(content) == 0:
        raise HTTPException(
            status_code=400,
            detail="Файл пустой или не может быть прочитан"
        )
    
    # Initialize logger
    import logging
    logger = logging.getLogger(__name__)
    
    # Check file size 
    # Polza.AI имеет ограничение на размер файлов
    # Для целых файлов: до 9MB (с учетом base64 ~12MB data URI)
    # Для частей (chunks): до 8MB (с учетом base64 ~11MB data URI)
    file_size_mb = len(content) / 1024 / 1024
    
    # Check if this is a chunk (filename contains "chunk" or "part")
    is_chunk = file.filename and ('chunk' in file.filename.lower() or 'part' in file.filename.lower())
    
    # Если файл больше 9MB и это не часть, автоматически разбиваем на части
    max_size_mb = 9
    max_size_bytes = max_size_mb * 1024 * 1024
    
    if len(content) > max_size_bytes and not is_chunk:
        # Автоматическое разбиение на части
        logger.info(f"File is too large ({file_size_mb:.2f} MB), will split into chunks automatically")
        return await transcribe_large_audio_auto_split(file, content, file_ext)
    
    # Если это часть и она слишком большая
    if is_chunk and len(content) > max_size_bytes:
        raise HTTPException(
            status_code=400, 
            detail=f"Часть файла слишком большая ({file_size_mb:.1f} MB). Максимум: {max_size_mb}MB. Попробуйте уменьшить длительность части при разделении."
        )
    
    try:
        # Log file info for debugging
        logger.info(f"Transcribe request - filename: {file.filename}, size: {len(content)} bytes, extension: {file_ext}")
        
        # Get API key
        api_key = os_module.getenv("POLZA_AI_API_KEY", "")
        
        if not api_key:
            logger.error("POLZA_AI_API_KEY not configured")
            raise HTTPException(status_code=500, detail="Polza.AI API key not configured")
        
        # Determine MIME type
        mime_types = {
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
            '.ogg': 'audio/ogg',
            '.m4a': 'audio/m4a',
            '.webm': 'audio/webm',
            '.mp4': 'video/mp4',
            '.mpeg': 'audio/mpeg',
            '.mpga': 'audio/mpeg',
        }
        mime_type = mime_types.get(file_ext, 'audio/mpeg')
        
        # Log request details for debugging
        logger.info(f"Transcription request: file_size={len(content)}, mime_type={mime_type}, model=whisper-1, is_chunk={is_chunk}")
        
        # Try base64 format first (as per API docs)
        base64_content = base64.b64encode(content).decode('utf-8')
        file_data_uri = f"data:{mime_type};base64,{base64_content}"
        
        data_uri_size_mb = len(file_data_uri) / 1024 / 1024
        logger.info(f"Base64 length: {len(base64_content)}, data URI length: {len(file_data_uri)} ({data_uri_size_mb:.2f} MB)")
        
        # Проверяем размер data URI
        # Base64 увеличивает размер на ~33%
        # Для целых файлов: 15MB * 1.33 ≈ 20MB data URI
        # Для частей: 8MB * 1.33 ≈ 11MB data URI
        max_data_uri_mb = 11 if is_chunk else 20
        if len(file_data_uri) > max_data_uri_mb * 1024 * 1024:
            logger.error(f"Data URI слишком большой: {data_uri_size_mb:.2f} MB (максимум: {max_data_uri_mb} MB)")
            raise HTTPException(
                status_code=400,
                detail=f"Файл слишком большой для отправки через data URI ({data_uri_size_mb:.2f} MB, максимум: {max_data_uri_mb} MB). "
                       f"Попробуйте уменьшить размер части до 8MB или меньше при разделении файла."
            )
        
        # Prepare request payload according to Polza.AI API docs
        # Try whisper-1 first (more stable), fallback to gpt-4o-mini-transcribe if needed
        payload = {
            "model": "whisper-1",  # Using whisper-1 as it's more stable
            "file": file_data_uri,
            "language": "ru",  # Russian by default
        }
        
        logger.info(f"Payload size: {len(str(payload)) / 1024 / 1024:.2f} MB (JSON serialized)")
        
        # Call Whisper API (correct URL: /api/v1/audio/transcriptions)
        # Увеличиваем таймаут для больших файлов и добавляем retry
        timeout = httpx.Timeout(300.0, connect=30.0, read=300.0, write=300.0, pool=30.0)
        async with httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)) as client:
            max_retries = 3
            retry_delay = 2.0
            
            response = None
            for attempt in range(max_retries):
                try:
                    logger.info(f"Attempting API request (attempt {attempt + 1}/{max_retries})")
                    logger.info(f"Request URL: https://api.polza.ai/api/v1/audio/transcriptions")
                    logger.info(f"Payload model: {payload['model']}, language: {payload['language']}")
                    logger.info(f"File data URI length: {len(payload['file'])} chars ({len(payload['file']) / 1024 / 1024:.2f} MB)")
                    logger.info(f"API key: {api_key[:10]}... (truncated for security)")
                    
                    response = await client.post(
                        "https://api.polza.ai/api/v1/audio/transcriptions",
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
                    logger.info(f"Request sent successfully, waiting for response...")
                    break  # Успешный запрос, выходим из цикла retry
                except (httpx.ReadError, httpx.ConnectError, httpx.NetworkError) as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"Network error on attempt {attempt + 1}: {str(e)}. Retrying in {retry_delay}s...")
                        import asyncio
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                    else:
                        logger.error(f"Network error after {max_retries} attempts: {str(e)}")
                        raise HTTPException(
                            status_code=503,
                            detail=f"Не удалось подключиться к API транскрипции после {max_retries} попыток. Возможно, файл слишком большой или проблемы с сетью."
                        )
                except httpx.TimeoutException as e:
                    logger.error(f"Timeout error: {str(e)}")
                    raise HTTPException(
                        status_code=504,
                        detail=f"Таймаут при запросе к API транскрипции. Файл может быть слишком большим ({file_size_mb:.1f} MB)."
                    )
                except httpx.HTTPStatusError as e:
                    # HTTP ошибки не требуют retry, сразу обрабатываем
                    logger.error(f"HTTP error: {e.response.status_code}, {e.response.text}")
                    try:
                        error_json = e.response.json()
                        error_message = error_json.get("error", {}).get("message", e.response.text)
                        raise HTTPException(
                            status_code=e.response.status_code,
                            detail=f"Transcription API error: {error_message}"
                        )
                    except:
                        raise HTTPException(
                            status_code=e.response.status_code,
                            detail=f"Transcription API HTTP error: {e.response.text}"
                        )
            
            if response is None:
                raise HTTPException(
                    status_code=500,
                    detail="Не удалось получить ответ от API транскрипции"
                )
            
            logger.info(f"API response status: {response.status_code}")
            
            if response.status_code not in (200, 201):
                error_detail = response.text
                logger.error(f"API error response: {error_detail}")
                
                # Try to parse error for better message
                try:
                    error_json = response.json()
                    error_message = error_json.get("error", {}).get("message", error_detail)
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Transcription API error: {error_message}"
                    )
                except:
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Transcription API error: {error_detail}"
                    )
            
            result = response.json()
            
            # Log response for debugging
            import logging
            logger = logging.getLogger(__name__)
            logger.info(f"Transcription API response: status={response.status_code}, has_text={'text' in result}")
            
            # Return full response with all metadata
            transcription_text = result.get("text", "")
            if not transcription_text:
                logger.warning(f"Empty transcription text in response: {result}")
                raise HTTPException(
                    status_code=500,
                    detail="Transcription API returned empty text"
                )
            
            return {
                "transcription": transcription_text,
                "language": result.get("language", "ru"),
                "duration": result.get("duration"),
                "segments": result.get("segments", []),
                "usage": result.get("usage", {}),
            }
    
    except httpx.TimeoutException:
        logger.error("Transcription request timed out")
        raise HTTPException(status_code=504, detail="Transcription request timed out")
    except httpx.ReadError as e:
        logger.error(f"Read error during transcription: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail=f"Ошибка чтения ответа от API. Файл может быть слишком большим. Попробуйте уменьшить размер части."
        )
    except httpx.ConnectError as e:
        logger.error(f"Connection error: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail="Не удалось подключиться к API транскрипции. Проверьте интернет-соединение."
        )
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Transcription error: {str(e)}\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Error transcribing audio: {str(e)}")


@app.post("/api/v1/transcribe/video")
async def transcribe_video(file: UploadFile = File(...)):
    """
    Transcribe video file by extracting audio first, then transcribing using Whisper API via Polza.AI
    
    Supported video formats: MP4, WEBM, AVI, MOV, MKV
    No limit on video file size - extracted audio is automatically split into chunks if > 9MB
    Chunk durations: 30, 20, 15, 10, 5, or 3 minutes (adaptive based on size)
    """
    import tempfile
    import os as os_module
    import subprocess
    import shutil
    import base64
    
    # Validate file type - only video formats
    video_extensions = {'.mp4', '.webm', '.avi', '.mov', '.mkv', '.m4v', '.flv', '.wmv'}
    file_ext = os_module.path.splitext(file.filename)[1].lower() if file.filename else ''
    
    # If no extension in filename, try to detect from content type
    if not file_ext and hasattr(file, 'content_type') and file.content_type:
        content_type_map = {
            'video/mp4': '.mp4',
            'video/webm': '.webm',
            'video/quicktime': '.mov',
            'video/x-msvideo': '.avi',
            'video/x-matroska': '.mkv',
        }
        file_ext = content_type_map.get(file.content_type, '')
    
    if file_ext not in video_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video format: {file_ext or 'unknown'}. Allowed: {', '.join(video_extensions)}. Filename: {file.filename}"
        )
    
    # Read file content
    content = await file.read()
    
    if not content or len(content) == 0:
        raise HTTPException(
            status_code=400,
            detail="Файл пустой или не может быть прочитан"
        )
    
    # No size limit on video file - we'll check extracted audio size instead
    file_size_mb = len(content) / 1024 / 1024
    logger.info(f"Video file size: {file_size_mb:.2f} MB (no limit on video, will check extracted audio)")
    
    # Create temporary directory for processing
    temp_dir = tempfile.mkdtemp()
    input_video = os_module.path.join(temp_dir, f"input{file_ext}")
    output_audio = os_module.path.join(temp_dir, "extracted_audio.mp3")
    
    try:
        logger.info(f"Video transcription request - filename: {file.filename}, size: {len(content)} bytes, extension: {file_ext}")
        
        # Save uploaded video file
        with open(input_video, 'wb') as f:
            f.write(content)
        logger.info(f"Video file saved to: {input_video}")
        
        # Extract audio from video using ffmpeg
        logger.info("Extracting audio from video...")
        cmd = [
            'ffmpeg',
            '-i', input_video,
            '-vn',  # No video
            '-acodec', 'libmp3lame',  # MP3 codec
            '-ar', '44100',  # Sample rate
            '-ac', '2',  # Stereo
            '-b:a', '192k',  # Audio bitrate
            '-y',  # Overwrite output file
            output_audio
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minutes timeout
        )
        
        if result.returncode != 0:
            logger.error(f"FFmpeg stderr: {result.stderr}")
            logger.error(f"FFmpeg stdout: {result.stdout}")
            raise HTTPException(
                status_code=500,
                detail=f"Ошибка при извлечении аудио из видео: {result.stderr[:500]}"
            )
        
        if not os_module.path.exists(output_audio):
            raise HTTPException(
                status_code=500,
                detail="Не удалось извлечь аудио из видео"
            )
        
        # Read extracted audio
        with open(output_audio, 'rb') as f:
            audio_content = f.read()
        
        audio_size_mb = len(audio_content) / 1024 / 1024
        logger.info(f"Audio extracted successfully: {audio_size_mb:.2f} MB")
        
        # Check if extracted audio is too large - if so, split it automatically
        max_size_bytes = 9 * 1024 * 1024  # 9MB limit
        if len(audio_content) > max_size_bytes:
            logger.info(f"Extracted audio is too large ({audio_size_mb:.2f} MB), will split into chunks automatically")
            # Save extracted audio to a temporary file and use it for splitting
            extracted_audio_file = os_module.path.join(temp_dir, "extracted_audio_for_split.mp3")
            with open(extracted_audio_file, 'wb') as f:
                f.write(audio_content)
            
            # Create a temporary UploadFile-like object for the extracted audio
            from io import BytesIO
            audio_file_obj = BytesIO(audio_content)
            # Reset file pointer
            audio_file_obj.seek(0)
            audio_upload_file = UploadFile(
                filename=f"extracted_audio_{file.filename or 'video'}.mp3",
                file=audio_file_obj
            )
            # Use the auto-split function to transcribe the extracted audio
            result = await transcribe_large_audio_auto_split(audio_upload_file, audio_content, '.mp3')
            # Add video-specific information to the result
            result["video_filename"] = file.filename
            result["audio_extracted"] = True
            return result
        
        # Now transcribe the extracted audio using the existing transcription logic
        # Get API key
        api_key = os_module.getenv("POLZA_AI_API_KEY", "")
        
        if not api_key:
            logger.error("POLZA_AI_API_KEY not configured")
            raise HTTPException(status_code=500, detail="Polza.AI API key not configured")
        
        # Prepare audio for transcription
        base64_audio = base64.b64encode(audio_content).decode('utf-8')
        audio_data_uri = f"data:audio/mpeg;base64,{base64_audio}"
        
        data_uri_size_mb = len(audio_data_uri) / 1024 / 1024
        logger.info(f"Audio data URI size: {data_uri_size_mb:.2f} MB")
        
        if len(audio_data_uri) > 20 * 1024 * 1024:  # 20MB limit for data URI
            raise HTTPException(
                status_code=400,
                detail=f"Извлеченное аудио слишком большое для отправки ({data_uri_size_mb:.2f} MB). Максимум: 20MB."
            )
        
        # Prepare request payload
        payload = {
            "model": "whisper-1",
            "file": audio_data_uri,
            "language": "ru",
        }
        
        logger.info("Sending audio to transcription API...")
        
        # Call Whisper API
        timeout = httpx.Timeout(300.0, connect=30.0, read=300.0, write=300.0, pool=30.0)
        async with httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)) as client:
            max_retries = 3
            retry_delay = 2.0
            
            response = None
            for attempt in range(max_retries):
                try:
                    logger.info(f"Transcription API request (attempt {attempt + 1}/{max_retries})")
                    
                    response = await client.post(
                        "https://api.polza.ai/api/v1/audio/transcriptions",
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
                    logger.info(f"Transcription API response status: {response.status_code}")
                    break
                except (httpx.ReadError, httpx.ConnectError, httpx.NetworkError) as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"Network error on attempt {attempt + 1}: {str(e)}. Retrying in {retry_delay}s...")
                        import asyncio
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2
                    else:
                        logger.error(f"Network error after {max_retries} attempts: {str(e)}")
                        raise HTTPException(
                            status_code=503,
                            detail=f"Не удалось подключиться к API транскрипции после {max_retries} попыток."
                        )
                except httpx.TimeoutException as e:
                    logger.error(f"Timeout error: {str(e)}")
                    raise HTTPException(
                        status_code=504,
                        detail=f"Таймаут при запросе к API транскрипции. Видео может быть слишком большим."
                    )
                except httpx.HTTPStatusError as e:
                    logger.error(f"HTTP error: {e.response.status_code}, {e.response.text}")
                    try:
                        error_json = e.response.json()
                        error_message = error_json.get("error", {}).get("message", e.response.text)
                        raise HTTPException(
                            status_code=e.response.status_code,
                            detail=f"Transcription API error: {error_message}"
                        )
                    except:
                        raise HTTPException(
                            status_code=e.response.status_code,
                            detail=f"Transcription API HTTP error: {e.response.text}"
                        )
            
            if response is None:
                raise HTTPException(
                    status_code=500,
                    detail="Не удалось получить ответ от API транскрипции"
                )
            
            if response.status_code not in (200, 201):
                error_detail = response.text
                logger.error(f"API error response: {error_detail}")
                try:
                    error_json = response.json()
                    error_message = error_json.get("error", {}).get("message", error_detail)
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Transcription API error: {error_message}"
                    )
                except:
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Transcription API error: {error_detail}"
                    )
            
            result = response.json()
            transcription_text = result.get("text", "")
            
            if not transcription_text:
                logger.warning(f"Empty transcription text in response: {result}")
                raise HTTPException(
                    status_code=500,
                    detail="Transcription API returned empty text"
                )
            
            logger.info(f"Video transcription completed successfully: {len(transcription_text)} characters")
            
            return {
                "transcription": transcription_text,
                "language": result.get("language", "ru"),
                "duration": result.get("duration"),
                "segments": result.get("segments", []),
                "usage": result.get("usage", {}),
                "video_filename": file.filename,
                "audio_extracted": True,
            }
    
    except subprocess.TimeoutExpired:
        logger.error("FFmpeg operation timed out")
        raise HTTPException(status_code=504, detail="Операция извлечения аудио превысила время ожидания")
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Error transcribing video: {str(e)}\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Ошибка при транскрибации видео: {str(e)}")
    finally:
        # Cleanup temporary files
        if os_module.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


# Transcription storage endpoints
class SaveTranscriptionRequest(BaseModel):
    text: str = Field(..., description="Transcription text")
    filename: str = Field(..., description="Original filename")
    file_size: int = Field(..., description="File size in bytes")


@app.post("/api/v1/transcriptions/save")
async def save_transcription(request: SaveTranscriptionRequest):
    """
    Save transcription to Qdrant
    
    Args:
        request: Transcription data
        
    Returns:
        Transcription ID and success message
    """
    try:
        transcription_id = str(uuid.uuid4())
        qdrant = get_qdrant_service()
        
        qdrant.save_transcription(
            transcription_id=transcription_id,
            text=request.text,
            filename=request.filename,
            file_size=request.file_size,
        )
        
        return {
            "transcription_id": transcription_id,
            "message": "Transcription saved successfully"
        }
    except Exception as e:
        logger.error(f"Error saving transcription: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error saving transcription: {str(e)}")


@app.get("/api/v1/transcriptions")
async def get_transcriptions(limit: int = 50, offset: int = 0):
    """
    Get list of transcriptions from Qdrant
    
    Args:
        limit: Maximum number of results (default: 50)
        offset: Offset for pagination (default: 0)
        
    Returns:
        List of transcriptions
    """
    try:
        qdrant = get_qdrant_service()
        transcriptions = qdrant.get_transcriptions(limit=limit, offset=offset)
        
        return {
            "transcriptions": transcriptions,
            "count": len(transcriptions)
        }
    except Exception as e:
        logger.error(f"Error getting transcriptions: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting transcriptions: {str(e)}")


@app.delete("/api/v1/transcriptions/{transcription_id}")
async def delete_transcription(transcription_id: str):
    """
    Delete transcription from Qdrant
    
    Args:
        transcription_id: Transcription ID to delete
        
    Returns:
        Success message
    """
    try:
        qdrant = get_qdrant_service()
        deleted = qdrant.delete_transcription(transcription_id=transcription_id)
        
        if deleted:
            return {"message": "Transcription deleted successfully"}
        else:
            raise HTTPException(status_code=404, detail="Transcription not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting transcription: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error deleting transcription: {str(e)}")


# Catch-all route for SPA - must be last
@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    """
    Serve React app for all non-API routes
    This allows React Router to handle client-side routing
    """
    # Don't serve index.html for API routes or static files
    if full_path.startswith(("api/", "books/", "health", "lightrag/", "documents/", "graphs", "graph/", "static/", "docs", "openapi.json", "post", "tools", "transcribe", "transcriptions")):
        raise HTTPException(status_code=404, detail="Not found")
    
    index_path = static_dir / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {"message": "Launches UI API", "version": "0.1.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

