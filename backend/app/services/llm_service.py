"""Service for text generation using OpenRouter API"""

import os
import logging
import httpx
from typing import Optional, List, Dict, Any
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class LLMService:
    """Service for text generation via OpenRouter API (OpenAI-compatible)"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_url: Optional[str] = None,
        model: str = "deepseek/deepseek-chat",
    ):
        """
        Initialize LLM service

        Args:
            api_key: OpenRouter API key (default: from OPENROUTER_API_KEY env var)
            api_url: OpenRouter API URL (default: from OPENROUTER_API_URL env var or https://openrouter.ai/api/v1)
            model: Model name (default: deepseek/deepseek-chat)
        """
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY", "")
        self.api_url = (api_url or os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1")).rstrip("/")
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
            raise ValueError("OpenRouter API key is required. Set OPENROUTER_API_KEY environment variable.")

        model_name = override_model or self.model

        messages = []

        if system_prompt and system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            logger.info(f"LLMService: System prompt added ({len(system_prompt)} chars), user prompt ({len(prompt)} chars)")
        else:
            messages.append({"role": "user", "content": prompt})
            logger.info(f"LLMService: User prompt only ({len(prompt)} chars)")

        payload = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
        }

        if max_tokens:
            payload["max_tokens"] = max_tokens

        logger.info(f"LLMService: Sending request to {self.api_url}/chat/completions")
        logger.info(f"LLMService: Model: {model_name}, Messages count: {len(messages)}")
        logger.info(f"LLMService: Total prompt length: {sum(len(m.get('content', '')) for m in messages)} chars")
        logger.debug(f"LLMService: Payload (without API key): {payload}")

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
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
            except httpx.HTTPStatusError as e:
                error_detail = "Unknown error"
                try:
                    error_data = e.response.json()
                    error_detail = error_data.get("error", {}).get("message", str(e.response.text))
                    logger.error(f"LLMService: API error response: {error_data}")
                except Exception:
                    error_detail = str(e.response.text)
                    logger.error(f"LLMService: API error (non-JSON): {error_detail}")

                logger.error(f"LLMService: HTTP {e.response.status_code} error: {error_detail}")
                raise ValueError(f"API error ({e.response.status_code}): {error_detail}")
            except httpx.RequestError as e:
                logger.error(f"LLMService: Request error: {e}")
                raise ValueError(f"Request error: {str(e)}")

            if "usage" in data:
                usage = data["usage"]
                logger.info(f"LLMService: API usage - prompt_tokens: {usage.get('prompt_tokens', 0)}, "
                          f"completion_tokens: {usage.get('completion_tokens', 0)}, "
                          f"total_tokens: {usage.get('total_tokens', 0)}")

            if "choices" in data and len(data["choices"]) > 0:
                result = data["choices"][0]["message"]["content"]
                logger.info(f"LLMService: Response received ({len(result)} chars)")
                return result
            else:
                logger.error(f"LLMService: Invalid response from API: {data}")
                raise ValueError("Invalid response from OpenRouter API")
