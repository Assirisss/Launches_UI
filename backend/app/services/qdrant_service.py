"""Service for working with Qdrant vector database"""

import os
import uuid
import socket
import logging
import time
from datetime import datetime
from typing import List, Optional, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue, FilterSelector
from backend.app.models.document import Chunk, SearchResult

logger = logging.getLogger(__name__)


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
            url: Qdrant URL (default: from QDRANT_URL env var or auto-detect)
            collection_name: Default collection name (default: books_posts)
            vector_size: Vector dimension size (default: 3072)
        """
        # Auto-detect Qdrant URL
        try:
            socket.gethostbyname('qdrant')
            default_url = "http://qdrant:6333"
        except socket.gaierror:
            default_url = "http://localhost:6333"

        self.url = url or os.getenv("QDRANT_URL", default_url)
        self.collection_name = collection_name
        self.vector_size = vector_size
        self._client = None

    def _get_client(self, force_reconnect: bool = False):
        """Get or create Qdrant client with error handling"""
        if self._client is None or force_reconnect:
            if force_reconnect and self._client is not None:
                logger.warning(f"Force reconnecting to Qdrant at {self.url}")
                self._client = None

            try:
                logger.info(f"Connecting to Qdrant at {self.url}")
                self._client = QdrantClient(url=self.url, timeout=30)
            except Exception as e:
                logger.error(f"Failed to create Qdrant client at {self.url}: {str(e)}")
                self._client = None
                raise ConnectionError(f"Failed to connect to Qdrant at {self.url}: {e}")
        return self._client

    def test_connection(self) -> Dict[str, Any]:
        """Test Qdrant connection and return status"""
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
                        "vectors_count": getattr(info, 'vectors_count', None)
                    })
                except Exception as e:
                    collection_info.append({"name": col.name, "error": str(e)})

            return {
                "status": "connected",
                "url": self.url,
                "collections_count": len(collections.collections),
                "collections": collection_info
            }
        except Exception as e:
            logger.error(f"Qdrant connection test failed: {str(e)}")
            return {"status": "error", "url": self.url, "error": str(e)}

    def ensure_collection(self, collection_name: Optional[str] = None) -> None:
        """Ensure collection exists, create if not"""
        name = collection_name or self.collection_name
        client = self._get_client()

        try:
            collections = client.get_collections().collections
            collection_names = [col.name for col in collections]

            if name not in collection_names:
                logger.info(f"Creating Qdrant collection '{name}' (vector_size={self.vector_size})")
                try:
                    client.create_collection(
                        collection_name=name,
                        vectors_config=VectorParams(size=self.vector_size, distance=Distance.COSINE),
                    )
                    logger.info(f"Collection '{name}' created successfully")
                except Exception as create_error:
                    # Если коллекция уже существует (409 Conflict) - это нормально
                    # Может произойти в случае race condition между проверкой и созданием
                    error_str = str(create_error)
                    if "already exists" in error_str.lower() or "409" in error_str or "Conflict" in error_str:
                        logger.debug(f"Collection '{name}' already exists (created by another process)")
                    else:
                        # Другие ошибки пробрасываем дальше
                        raise
            else:
                logger.debug(f"Collection '{name}' already exists")
        except Exception as e:
            # Если это ошибка "уже существует" - это не критично
            error_str = str(e)
            if "already exists" in error_str.lower() or "409" in error_str or "Conflict" in error_str:
                logger.debug(f"Collection '{name}' already exists (expected)")
            else:
                logger.error(f"Error ensuring collection '{name}': {e}", exc_info=True)
                raise

    def insert_chunks(
        self,
        chunks: List[Chunk],
        embeddings: List[List[float]],
        user_id: str,
        collection_name: Optional[str] = None,
    ) -> List[str]:
        """Insert chunks with embeddings into Qdrant"""
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks must match number of embeddings")

        name = collection_name or self.collection_name
        self.ensure_collection(name)

        points = []
        for chunk, embedding in zip(chunks, embeddings):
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
                    "user_id": user_id,
                    **chunk.metadata,
                },
            )
            points.append(point)

        client = self._get_client()
        client.upsert(collection_name=name, points=points)

        return [point.id for point in points]

    def search(
        self,
        query_vector: List[float],
        limit: int = 10,
        collection_name: Optional[str] = None,
        book_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> List[SearchResult]:
        """Search for similar chunks, optionally filtered by book_id and/or user_id"""
        name = collection_name or self.collection_name

        query_filter = None
        filter_conditions = []

        if book_id:
            filter_conditions.append(
                FieldCondition(key="book_id", match=MatchValue(value=book_id))
            )

        if user_id:
            filter_conditions.append(
                FieldCondition(key="user_id", match=MatchValue(value=user_id))
            )

        if filter_conditions:
            query_filter = Filter(must=filter_conditions)

        client = self._get_client()
        query_response = client.query_points(
            collection_name=name,
            query=query_vector,
            limit=limit,
            query_filter=query_filter,
            with_payload=True,
            with_vectors=False,
        )
        results = query_response.points

        search_results = []
        for result in results:
            payload = result.payload
            try:
                score_value = float(result.score)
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
        """Get list of collection names"""
        client = self._get_client()
        collections = client.get_collections().collections
        return [col.name for col in collections]

    def delete_collection(self, collection_name: str) -> bool:
        """Delete a collection"""
        try:
            client = self._get_client()
            client.delete_collection(collection_name)
            return True
        except Exception:
            return False

    def get_collection_info(self, collection_name: Optional[str] = None) -> Dict[str, Any]:
        """Get collection information"""
        name = collection_name or self.collection_name
        client = self._get_client()
        info = client.get_collection(name)
        return {
            "name": name,
            "vectors_count": info.points_count,
            "config": {
                "vector_size": info.config.params.vectors.size,
                "distance": info.config.params.vectors.distance,
            },
        }

    def get_books(
        self,
        collection_name: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get list of unique books from collection, optionally filtered by user_id"""
        try:
            name = collection_name or self.collection_name
            client = self._get_client()

            books_dict = {}
            offset = None

            query_filter = None
            if user_id:
                query_filter = Filter(
                    must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]
                )

            while True:
                try:
                    result = client.scroll(
                        collection_name=name,
                        limit=100,
                        offset=offset,
                        scroll_filter=query_filter,
                        with_payload=True,
                        with_vectors=False
                    )

                    points, next_offset = result

                    if not points:
                        break

                    for point in points:
                        payload = point.payload or {}
                        book_id = payload.get("book_id")
                        if book_id:
                            if book_id not in books_dict:
                                books_dict[book_id] = {
                                    "book_id": book_id,
                                    "book_title": payload.get("book_title", "Без названия"),
                                    "chunks_count": 0,
                                    "user_id": payload.get("user_id", ""),
                                    "metadata": payload.get("metadata", {})
                                }
                            books_dict[book_id]["chunks_count"] += 1

                    if next_offset is None:
                        break
                    offset = next_offset
                except Exception as scroll_error:
                    logger.error(f"Error scrolling collection {name}: {str(scroll_error)}")
                    break

            return list(books_dict.values())

        except Exception as e:
            logger.error(f"Error in get_books: {str(e)}")
            raise

    def delete_book_by_id(self, book_id: str, collection_name: Optional[str] = None) -> int:
        """Delete all chunks for a specific book by book_id"""
        try:
            name = collection_name or self.collection_name
            client = self._get_client()

            delete_filter = Filter(
                must=[FieldCondition(key="book_id", match=MatchValue(value=book_id))]
            )

            # Count points to be deleted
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
                client.delete(
                    collection_name=name,
                    points_selector=FilterSelector(filter=delete_filter),
                )
                logger.info(f"Deleted {deleted_count} chunks for book {book_id}")

            return deleted_count

        except Exception as e:
            logger.error(f"Error deleting book {book_id}: {str(e)}")
            raise

    def save_transcription(
        self,
        transcription_id: str,
        text: str,
        filename: str,
        file_size: int,
        user_id: str,
        collection_name: str = "transcriptions",
        title: Optional[str] = None,
    ) -> str:
        """Save transcription to Qdrant"""
        name = collection_name
        self.ensure_collection(name)

        zero_vector = [0.0] * self.vector_size

        payload = {
            "text": text,
            "filename": filename,
            "file_size": file_size,
            "text_length": len(text),
            "user_id": user_id,
            "created_at": datetime.now().isoformat(),
            "timestamp": int(time.time()),
        }
        
        # Добавляем title если указан
        if title:
            payload["title"] = title

        point = PointStruct(
            id=transcription_id,
            vector=zero_vector,
            payload=payload,
        )

        client = self._get_client()
        client.upsert(collection_name=name, points=[point])

        return transcription_id

    def get_transcriptions(
        self,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
        collection_name: str = "transcriptions",
    ) -> List[Dict[str, Any]]:
        """Get list of transcriptions from collection, optionally filtered by user_id"""
        name = collection_name
        client = self._get_client()

        query_filter = None
        if user_id:
            query_filter = Filter(
                must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]
            )

        result = client.scroll(
            collection_name=name,
            limit=limit,
            offset=offset,
            scroll_filter=query_filter,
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
                "user_id": payload.get("user_id", ""),
                "created_at": payload.get("created_at", ""),
                "timestamp": payload.get("timestamp", 0),
                "title": payload.get("title", None),
            })

        transcriptions.sort(key=lambda x: x.get("timestamp", 0), reverse=True)

        return transcriptions

    def get_transcription_by_id(
        self,
        transcription_id: str,
        collection_name: str = "transcriptions",
    ) -> Optional[Dict[str, Any]]:
        """Get a single transcription by ID"""
        try:
            client = self._get_client()
            points = client.retrieve(
                collection_name=collection_name,
                ids=[transcription_id],
                with_payload=True,
                with_vectors=False,
            )
            if not points:
                return None
            point = points[0]
            return {
                "id": str(point.id),
                "user_id": point.payload.get("user_id", ""),
                **point.payload,
            }
        except Exception:
            return None

    def delete_transcription(
        self,
        transcription_id: str,
        user_id: Optional[str] = None,
        collection_name: str = "transcriptions",
    ) -> bool:
        """Delete transcription from collection. If user_id provided, verifies ownership first."""
        try:
            name = collection_name
            client = self._get_client()

            if user_id:
                transcription = self.get_transcription_by_id(transcription_id, name)
                if not transcription:
                    return False
                if transcription.get("user_id") != user_id:
                    return False

            client.delete(collection_name=name, points_selector=[transcription_id])
            return True
        except Exception as e:
            logger.error(f"Failed to delete transcription {transcription_id}: {e}", exc_info=True)
            return False

    def init_default_collections(self) -> None:
        """Initialize default Qdrant collections on application startup"""
        default_collections = [
            "books_posts",
            "books_objections",
            "books_offers",
            "transcriptions"
        ]
        
        logger.info("Initializing default Qdrant collections...")
        for collection_name in default_collections:
            try:
                self.ensure_collection(collection_name)
            except Exception as e:
                logger.error(f"Failed to initialize collection '{collection_name}': {e}", exc_info=True)
        logger.info("Default Qdrant collections initialization completed")
