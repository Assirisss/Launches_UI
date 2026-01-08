"""Offers management router."""
import logging
import sys
import io
import uuid
import json
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, UploadFile, File, Form, Depends
from pypdf import PdfReader

# Handle imports - support both direct import and package import
try:
    from backend.app.models.offer import OfferCreate, OfferUpdate, OfferResponse
    from backend.app.services.offer_service import (
        create_offer,
        get_offer,
        list_offers,
        update_offer,
        delete_offer,
    )
    from backend.app.core.dependencies import get_current_user
except ImportError:
    # Fallback for direct file import
    backend_path = Path(__file__).parent.parent.parent
    if str(backend_path) not in sys.path:
        sys.path.insert(0, str(backend_path))
    from app.models.offer import OfferCreate, OfferUpdate, OfferResponse
    from app.services.offer_service import (
        create_offer,
        get_offer,
        list_offers,
        update_offer,
        delete_offer,
    )
    from app.core.dependencies import get_current_user

router = APIRouter(prefix="/offers", tags=["Offers"])

logger = logging.getLogger(__name__)


@router.get("", response_model=List[OfferResponse])
async def get_offers(current_user: dict = Depends(get_current_user)):
    """Get list of all offers for the current user."""
    try:
        offers = await list_offers(current_user["id"])
        return offers
    except Exception as e:
        logger.error(f"Error getting offers: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve offers: {str(e)}"
        )


# Специфичные маршруты должны быть ПЕРЕД параметризованными
@router.get("/list")
async def list_offer_books(collection_name: Optional[str] = None, current_user: dict = Depends(get_current_user)):
    """
    Get list of all offer books in Qdrant for current user.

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

        qdrant = QdrantService(collection_name=collection_name or "books_offers")

        import asyncio
        import concurrent.futures
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            books = await loop.run_in_executor(
                executor,
                lambda: qdrant.get_books(collection_name or "books_offers", user_id)
            )

        return {"books": books}
    except Exception as e:
        logger.error(f"Error getting offer books list: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error getting offer books list: {str(e)}"
        )


@router.post("/upload-file")
async def upload_offer_book_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    metadata: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload a book file for offers to Qdrant.
    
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
        from backend.app.services.embedding_service import EmbeddingService, get_user_embedding_api_key
        from backend.app.services.qdrant_service import QdrantService

        # Get API key from user settings
        user_id = current_user["id"]
        api_key = await get_user_embedding_api_key(user_id)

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
        book_metadata["offer_book"] = True  # Mark as offer book
        
        # Generate book ID
        book_id = str(uuid.uuid4())
        
        # Get services
        chunking = ChunkingService(chunk_size=1024, overlap=50)
        embedding = EmbeddingService(api_key=api_key)
        qdrant = QdrantService(collection_name="books_offers")
        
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
            "message": "Offer book uploaded successfully"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error uploading offer book file: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@router.delete("/books/{book_id}")
async def delete_offer_book(book_id: str, collection_name: Optional[str] = None, current_user: dict = Depends(get_current_user)):
    """
    Delete an offer book and all its chunks from Qdrant.
    
    Args:
        book_id: Book ID to delete
        collection_name: Optional collection name (default: books_offers)
    
    Returns:
        Success message with number of deleted chunks
    """
    try:
        backend_path = Path(__file__).parent.parent.parent
        if str(backend_path) not in sys.path:
            sys.path.insert(0, str(backend_path))
        
        from backend.app.services.qdrant_service import QdrantService
        
        qdrant = QdrantService(collection_name=collection_name or "books_offers")
        
        import asyncio
        import concurrent.futures
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            deleted_count = await loop.run_in_executor(
                executor,
                qdrant.delete_book_by_id,
                book_id,
                collection_name or "books_offers"
            )
        
        return {
            "message": f"Offer book {book_id} deleted successfully",
            "book_id": book_id,
            "deleted_chunks": deleted_count
        }
    except Exception as e:
        logger.error(f"Error deleting offer book {book_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error deleting offer book: {str(e)}"
        )


@router.get("/{offer_id}", response_model=OfferResponse)
async def get_offer_by_id(offer_id: str, current_user: dict = Depends(get_current_user)):
    """Get an offer by ID for the current user."""
    try:
        offer = await get_offer(offer_id, current_user["id"])
        if not offer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Offer with id {offer_id} not found"
            )
        return offer
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve offer: {str(e)}"
        )


@router.post("", response_model=OfferResponse, status_code=status.HTTP_201_CREATED)
async def create_new_offer(offer_data: OfferCreate, current_user: dict = Depends(get_current_user)):
    """Create a new offer for the current user."""
    try:
        offer = await create_offer(
            title=offer_data.title,
            content=offer_data.content,
            user_id=current_user["id"]
        )
        return offer
    except Exception as e:
        logger.error(f"Error creating offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create offer: {str(e)}"
        )


@router.put("/{offer_id}", response_model=OfferResponse)
async def update_offer_by_id(offer_id: str, offer_data: OfferUpdate, current_user: dict = Depends(get_current_user)):
    """Update an offer for the current user."""
    try:
        # Check if offer exists
        existing = await get_offer(offer_id, current_user["id"])
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Offer with id {offer_id} not found"
            )

        offer = await update_offer(
            offer_id=offer_id,
            user_id=current_user["id"],
            title=offer_data.title,
            content=offer_data.content
        )
        return offer
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update offer: {str(e)}"
        )


@router.delete("/{offer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_offer_by_id(offer_id: str, current_user: dict = Depends(get_current_user)):
    """Delete an offer for the current user."""
    try:
        deleted = await delete_offer(offer_id, current_user["id"])
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Offer with id {offer_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting offer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete offer: {str(e)}"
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



