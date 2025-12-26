"""Service for working with Qdrant vector database"""

import os
import uuid
from typing import List, Optional, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue, PointIdsList, FilterSelector
from models.document import Chunk, SearchResult


class QdrantService:
    """Service for managing Qdrant collections and vector operations"""

    def __init__(
        self,
        url: Optional[str] = None,
        collection_name: str = "books_posts",
        vector_size: int = 3072,
    ):
        """
        Initialize Qdrant service

        Args:
            url: Qdrant URL (default: from QDRANT_URL env var or http://qdrant:6333)
            collection_name: Default collection name (default: books_posts)
            vector_size: Vector dimension size (default: 3072)
        """
        # Auto-detect Qdrant URL: use localhost if running locally, qdrant hostname if in Docker
        # Check if we can resolve 'qdrant' hostname (only works in Docker network)
        import socket
        try:
            socket.gethostbyname('qdrant')
            # If we can resolve 'qdrant', we're likely in Docker network
            default_url = "http://qdrant:6333"
        except socket.gaierror:
            # Can't resolve 'qdrant', likely running locally
            default_url = "http://localhost:6333"
        
        self.url = url or os.getenv("QDRANT_URL", default_url)
        self.collection_name = collection_name
        self.vector_size = vector_size
        self._client = None  # Ленивая инициализация

    def _get_client(self, force_reconnect: bool = False):
        """Get or create Qdrant client with error handling"""
        import logging
        logger = logging.getLogger(__name__)
        
        if self._client is None or force_reconnect:
            if force_reconnect and self._client is not None:
                logger.warning(f"Force reconnecting to Qdrant at {self.url}")
                self._client = None
            
            try:
                logger.info(f"Connecting to Qdrant at {self.url}")
                # Create client with timeout
                self._client = QdrantClient(
                    url=self.url,
                    timeout=30  # Increased timeout to 30 seconds
                )
                # Don't test connection here - let operations fail naturally if connection is bad
                # This avoids slowing down every operation
            except Exception as e:
                logger.error(f"Failed to create Qdrant client at {self.url}: {str(e)}", exc_info=True)
                self._client = None  # Reset client on error
                raise ConnectionError(
                    f"Failed to connect to Qdrant at {self.url}. "
                    f"Make sure Qdrant is running. Error: {e}"
                )
        return self._client
    
    def test_connection(self) -> Dict[str, Any]:
        """Test Qdrant connection and return status"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            client = self._get_client(force_reconnect=True)
            collections = client.get_collections()
            collection_info = []
            for col in collections.collections:
                try:
                    info = client.get_collection(col.name)
                    collection_info.append({
                        "name": col.name,
                        "points_count": info.points_count,
                        "vectors_count": info.vectors_count if hasattr(info, 'vectors_count') else None
                    })
                except Exception as e:
                    logger.warning(f"Could not get info for collection {col.name}: {e}")
                    collection_info.append({"name": col.name, "error": str(e)})
            
            return {
                "status": "connected",
                "url": self.url,
                "collections_count": len(collections.collections),
                "collections": collection_info
            }
        except Exception as e:
            logger.error(f"Qdrant connection test failed: {str(e)}", exc_info=True)
            return {
                "status": "error",
                "url": self.url,
                "error": str(e)
            }

    def ensure_collection(self, collection_name: Optional[str] = None) -> None:
        """
        Ensure collection exists, create if not

        Args:
            collection_name: Collection name (default: self.collection_name)
        """
        name = collection_name or self.collection_name
        client = self._get_client()

        # Check if collection exists
        collections = client.get_collections().collections
        collection_names = [col.name for col in collections]

        if name not in collection_names:
            # Create collection
            client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE,
                ),
            )

    def insert_chunks(
        self,
        chunks: List[Chunk],
        embeddings: List[List[float]],
        collection_name: Optional[str] = None,
    ) -> List[str]:
        """
        Insert chunks with embeddings into Qdrant

        Args:
            chunks: List of Chunk objects
            embeddings: List of embedding vectors
            collection_name: Collection name (default: self.collection_name)

        Returns:
            List of inserted point IDs
        """
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks must match number of embeddings")

        name = collection_name or self.collection_name
        self.ensure_collection(name)

        points = []
        for chunk, embedding in zip(chunks, embeddings):
            # Generate unique UUID for chunk (Qdrant requires UUID or unsigned integer)
            chunk_id = str(uuid.uuid4())

            point = PointStruct(
                id=chunk_id,
                vector=embedding,
                payload={
                    "text": chunk.text,
                    "book_id": chunk.book_id,
                    "book_title": chunk.book_title,
                    "chunk_index": chunk.chunk_index,
                    "start_token": chunk.start_token,
                    "end_token": chunk.end_token,
                    **chunk.metadata,
                },
            )
            points.append(point)

        # Insert points
        client = self._get_client()
        operation_info = client.upsert(
            collection_name=name,
            points=points,
        )

        return [point.id for point in points]

    def search(
        self,
        query_vector: List[float],
        limit: int = 10,
        collection_name: Optional[str] = None,
        book_id: Optional[str] = None,
    ) -> List[SearchResult]:
        """
        Search for similar chunks

        Args:
            query_vector: Query embedding vector
            limit: Maximum number of results (default: 10)
            collection_name: Collection name (default: self.collection_name)
            book_id: Optional filter by book_id

        Returns:
            List of SearchResult objects
        """
        name = collection_name or self.collection_name

        # Build filter if book_id is specified
        query_filter = None
        if book_id:
            query_filter = Filter(
                must=[
                    FieldCondition(
                        key="book_id",
                        match=MatchValue(value=book_id),
                    )
                ]
            )

        # Search using query_points (Qdrant API)
        client = self._get_client()
        
        # Use query_points method (standard Qdrant API)
        query_response = client.query_points(
            collection_name=name,
            query=query_vector,  # Direct vector query
            limit=limit,
            query_filter=query_filter,
            with_payload=True,
            with_vectors=False,
        )
        results = query_response.points

        # Convert to SearchResult objects
        search_results = []
        for result in results:
            payload = result.payload
            # score might be a ScoredPoint with score attribute, or direct value
            score_value = result.score if hasattr(result.score, 'value') else result.score
            try:
                score_value = float(score_value)
            except (TypeError, ValueError):
                score_value = 0.0
            
            search_result = SearchResult(
                chunk_id=str(result.id),
                text=payload.get("text", ""),
                score=score_value,
                book_id=payload.get("book_id", ""),
                book_title=payload.get("book_title"),
                chunk_index=payload.get("chunk_index", 0),
                metadata={k: v for k, v in payload.items() if k not in ["text", "book_id", "book_title", "chunk_index"]},
            )
            search_results.append(search_result)

        return search_results

    def get_collections(self) -> List[str]:
        """
        Get list of collection names

        Returns:
            List of collection names
        """
        client = self._get_client()
        collections = client.get_collections().collections
        return [col.name for col in collections]

    def delete_collection(self, collection_name: str) -> bool:
        """
        Delete a collection

        Args:
            collection_name: Collection name to delete

        Returns:
            True if deleted, False if not found
        """
        try:
            client = self._get_client()
            client.delete_collection(collection_name)
            return True
        except Exception:
            return False

    def get_collection_info(self, collection_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Get collection information

        Args:
            collection_name: Collection name (default: self.collection_name)

        Returns:
            Collection information dictionary
        """
        name = collection_name or self.collection_name
        client = self._get_client()
        info = client.get_collection(name)
        return {
            "name": name,  # Use the collection name we passed, not info.name
            "vectors_count": info.points_count,
            "config": {
                "vector_size": info.config.params.vectors.size,
                "distance": info.config.params.vectors.distance,
            },
        }


    def get_books(self, collection_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get list of unique books from collection
        
        Args:
            collection_name: Collection name (default: self.collection_name)
            
        Returns:
            List of books with book_id, book_title, and chunks_count
        """
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            name = collection_name or self.collection_name
            client = self._get_client()
            
            logger.info(f"Getting books from collection: {name}")
            
            # Scroll through all points to get unique books
            books_dict = {}
            offset = None
            limit = 100
            
            logger.info(f"Starting to scroll collection {name}")
            while True:
                try:
                    result = client.scroll(
                        collection_name=name,
                        limit=limit,
                        offset=offset,
                        with_payload=True,
                        with_vectors=False
                    )
                    
                    points, next_offset = result
                    logger.info(f"Got {len(points) if points else 0} points in this batch")
                    
                    if not points:
                        break
                    
                    # Group by book_id
                    for point in points:
                        payload = point.payload or {}
                        book_id = payload.get("book_id")
                        if book_id:
                            if book_id not in books_dict:
                                books_dict[book_id] = {
                                    "book_id": book_id,
                                    "book_title": payload.get("book_title", "Без названия"),
                                    "chunks_count": 0,
                                    "metadata": payload.get("metadata", {})
                                }
                            books_dict[book_id]["chunks_count"] += 1
                    
                    if next_offset is None:
                        break
                    offset = next_offset
                except Exception as scroll_error:
                    logger.error(f"Error scrolling collection {name}: {str(scroll_error)}", exc_info=True)
                    break
            
            books_list = list(books_dict.values())
            logger.info(f"Found {len(books_list)} unique books in collection {name}")
            return books_list
            
        except Exception as e:
            logger.error(f"Error in get_books for collection {collection_name or self.collection_name}: {str(e)}", exc_info=True)
            raise

    def delete_book_by_id(
        self,
        book_id: str,
        collection_name: Optional[str] = None,
    ) -> int:
        """
        Delete all chunks for a specific book by book_id
        
        Args:
            book_id: Book ID to delete
            collection_name: Collection name (default: self.collection_name)
            
        Returns:
            Number of deleted points
        """
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            name = collection_name or self.collection_name
            client = self._get_client()
            
            logger.info(f"Deleting book {book_id} from collection: {name}")
            
            # Create filter to delete all points with this book_id
            delete_filter = Filter(
                must=[
                    FieldCondition(
                        key="book_id",
                        match=MatchValue(value=book_id),
                    )
                ]
            )
            
            # First, count points to be deleted by scrolling with filter
            point_ids = []
            offset = None
            while True:
                scroll_result = client.scroll(
                    collection_name=name,
                    scroll_filter=delete_filter,
                    limit=100,
                    offset=offset,
                    with_payload=False,
                    with_vectors=False
                )
                points, next_offset = scroll_result
                if not points:
                    break
                point_ids.extend([point.id for point in points])
                if next_offset is None:
                    break
                offset = next_offset
            
            deleted_count = len(point_ids)
            
            if deleted_count > 0:
                # Delete points using FilterSelector (more efficient for large deletions)
                client.delete(
                    collection_name=name,
                    points_selector=FilterSelector(filter=delete_filter),
                )
                logger.info(f"Deleted {deleted_count} chunks for book {book_id} from collection {name}")
            else:
                logger.warning(f"No chunks found for book {book_id} in collection {name}")
            
            return deleted_count
            
        except Exception as e:
            logger.error(f"Error deleting book {book_id} from collection {collection_name or self.collection_name}: {str(e)}", exc_info=True)
            raise

    def save_transcription(
        self,
        transcription_id: str,
        text: str,
        filename: str,
        file_size: int,
        collection_name: str = "transcriptions",
    ) -> str:
        """
        Save transcription to Qdrant
        
        Args:
            transcription_id: Unique transcription ID
            text: Transcription text
            filename: Original filename
            file_size: File size in bytes
            collection_name: Collection name (default: transcriptions)
            
        Returns:
            Point ID
        """
        import time
        from datetime import datetime
        
        name = collection_name
        self.ensure_collection(name)
        
        # Create a zero vector (we don't need embeddings for transcriptions, just storage)
        zero_vector = [0.0] * self.vector_size
        
        # Create point with transcription data
        point = PointStruct(
            id=transcription_id,
            vector=zero_vector,
            payload={
                "text": text,
                "filename": filename,
                "file_size": file_size,
                "text_length": len(text),
                "created_at": datetime.now().isoformat(),
                "timestamp": int(time.time()),
            },
        )
        
        # Insert point
        client = self._get_client()
        client.upsert(
            collection_name=name,
            points=[point],
        )
        
        return transcription_id

    def get_transcriptions(
        self,
        limit: int = 50,
        offset: int = 0,
        collection_name: str = "transcriptions",
    ) -> List[Dict[str, Any]]:
        """
        Get list of transcriptions from collection
        
        Args:
            limit: Maximum number of results (default: 50)
            offset: Offset for pagination (default: 0)
            collection_name: Collection name (default: transcriptions)
            
        Returns:
            List of transcription dictionaries
        """
        name = collection_name
        client = self._get_client()
        
        # Scroll through points
        result = client.scroll(
            collection_name=name,
            limit=limit,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        
        points, _ = result
        
        transcriptions = []
        for point in points:
            payload = point.payload
            transcriptions.append({
                "id": str(point.id),
                "text": payload.get("text", ""),
                "filename": payload.get("filename", "unknown"),
                "file_size": payload.get("file_size", 0),
                "text_length": payload.get("text_length", 0),
                "created_at": payload.get("created_at", ""),
                "timestamp": payload.get("timestamp", 0),
            })
        
        # Sort by timestamp descending (newest first)
        transcriptions.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
        
        return transcriptions

    def delete_transcription(
        self,
        transcription_id: str,
        collection_name: str = "transcriptions",
    ) -> bool:
        """
        Delete transcription from collection
        
        Args:
            transcription_id: Transcription ID to delete
            collection_name: Collection name (default: transcriptions)
            
        Returns:
            True if deleted, False if not found
        """
        try:
            name = collection_name
            client = self._get_client()
            client.delete(
                collection_name=name,
                points_selector=[transcription_id],
            )
            return True
        except Exception:
            return False

