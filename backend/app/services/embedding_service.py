"""Service for generating embeddings using Polza.AI"""

import os
import logging
import httpx
from typing import List, Optional
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


async def get_user_embedding_api_key(user_id: str) -> Optional[str]:
    """
    Get user's Polza API key from settings for embeddings.

    Args:
        user_id: User ID to get the key for

    Returns:
        API key string or None if not set
    """
    from backend.app.services.user_settings_service import get_user_setting

    try:
        settings = await get_user_setting(user_id, "polza_api_key")
        if settings and settings.get("api_key"):
            return settings["api_key"]
    except Exception as e:
        logger.error(f"Error getting user API key for embeddings: {e}")

    return None


class EmbeddingService:
    """Service for generating embeddings via Polza.AI API"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_url: str = "https://api.polza.ai/v1",
        model: str = "text-embedding-3-large",
        dimension: int = 3072,
        batch_size: int = 10,
    ):
        """
        Initialize embedding service

        Args:
            api_key: Polza.AI API key (default: from POLZA_AI_API_KEY env var)
            api_url: Polza.AI API URL (default: https://api.polza.ai/v1)
            model: Embedding model name (default: text-embedding-3-large)
            dimension: Embedding dimension (default: 3072)
            batch_size: Number of texts to process in one batch (default: 10)
        """
        self.api_key = api_key or os.getenv("POLZA_AI_API_KEY", "")
        self.api_url = api_url.rstrip("/")
        self.model = model
        self.dimension = dimension
        self.batch_size = batch_size

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Get embeddings for a batch of texts

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.api_url}/embeddings",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "input": texts,
                    "dimensions": self.dimension,
                },
            )
            response.raise_for_status()
            data = response.json()

            # Extract embeddings from response
            embeddings = [item["embedding"] for item in data.get("data", [])]
            return embeddings

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Get embeddings for multiple texts (with batching)

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        if not self.api_key:
            raise ValueError("Polza.AI API key is required. Set POLZA_AI_API_KEY environment variable.")

        all_embeddings = []

        # Process in batches
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            batch_embeddings = await self._get_embeddings_batch(batch)
            all_embeddings.extend(batch_embeddings)

        return all_embeddings

    async def get_embedding(self, text: str) -> List[float]:
        """
        Get embedding for a single text

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        embeddings = await self.get_embeddings([text])
        return embeddings[0] if embeddings else []
