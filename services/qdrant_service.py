"""Service for working with Qdrant vector database"""

import os
import uuid
from typing import List, Optional, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
from models.document import Chunk, SearchResult


class QdrantService:
    """Service for managing Qdrant collections and vector operations"""

    def __init__(
        self,
        url: Optional[str] = None,
        collection_name: str = "books",
        vector_size: int = 3072,
    ):
        """
        Initialize Qdrant service

        Args:
            url: Qdrant URL (default: from QDRANT_URL env var or http://qdrant:6333)
            collection_name: Default collection name (default: books)
            vector_size: Vector dimension size (default: 3072)
        """
        self.url = url or os.getenv("QDRANT_URL", "http://qdrant:6333")
        self.collection_name = collection_name
        self.vector_size = vector_size
        self._client = None  # Ленивая инициализация

    def _get_client(self):
        """Get or create Qdrant client with error handling"""
        if self._client is None:
            try:
                self._client = QdrantClient(url=self.url)
                # Проверяем подключение
                self._client.get_collections()
            except Exception as e:
                raise ConnectionError(
                    f"Failed to connect to Qdrant at {self.url}. "
                    f"Make sure Qdrant is running. Error: {e}"
                )
        return self._client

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

        # Search
        client = self._get_client()
        results = client.search(
            collection_name=name,
            query_vector=query_vector,
            limit=limit,
            query_filter=query_filter,
        )

        # Convert to SearchResult objects
        search_results = []
        for result in results:
            payload = result.payload
            search_result = SearchResult(
                chunk_id=str(result.id),
                text=payload.get("text", ""),
                score=result.score,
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
            "name": info.name,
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
        name = collection_name or self.collection_name
        client = self._get_client()
        
        # Scroll through all points to get unique books
        books_dict = {}
        offset = None
        limit = 100
        
        while True:
            result = client.scroll(
                collection_name=name,
                limit=limit,
                offset=offset,
                with_payload=True,
                with_vectors=False
            )
            
            points, next_offset = result
            
            if not points:
                break
            
            # Group by book_id
            for point in points:
                payload = point.payload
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
        
        return list(books_dict.values())

