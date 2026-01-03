"""Service for text generation using Polza.AI"""

import os
import logging
import httpx
from typing import Optional, List, Dict, Any
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


async def get_user_api_key(user_id: str) -> Optional[str]:
    """
    Get user's Polza API key from settings.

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
        logger.error(f"Error getting user API key: {e}")

    return None


class LLMService:
    """Service for text generation via Polza.AI API (OpenAI-compatible)"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_url: str = "https://api.polza.ai/v1",
        model: str = "gpt-4o",
    ):
        """
        Initialize LLM service

        Args:
            api_key: Polza.AI API key (default: from POLZA_AI_API_KEY env var)
            api_url: Polza.AI API URL (default: https://api.polza.ai/v1)
            model: Model name (default: gpt-4o)
        """
        self.api_key = api_key or os.getenv("POLZA_AI_API_KEY", "")
        self.api_url = api_url.rstrip("/")
        self.model = model

    def set_api_key(self, api_key: str):
        """Set the API key for this service instance."""
        self.api_key = api_key

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        override_model: Optional[str] = None,
    ) -> str:
        """
        Generate text using chat completion API

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature (0.0-2.0)
            override_model: Optional model name override

        Returns:
            Generated text
        """
        if not self.api_key:
            raise ValueError("Polza.AI API key is required. Set POLZA_AI_API_KEY environment variable.")

        model_name = override_model or self.model

        messages = []

        # Add system prompt if provided
        if system_prompt and system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt})
            logger.debug(f"LLMService: System prompt added ({len(system_prompt)} chars)")

        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
        }

        if max_tokens:
            payload["max_tokens"] = max_tokens

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.api_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

            # Extract text from response
            if "choices" in data and len(data["choices"]) > 0:
                result = data["choices"][0]["message"]["content"]
                logger.debug(f"LLMService: Response received ({len(result)} chars)")
                return result
            else:
                logger.error(f"LLMService: Invalid response from API: {data}")
                raise ValueError("Invalid response from Polza.AI API")
