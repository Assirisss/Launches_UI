"""Service for text generation using Polza.AI"""

import os
import httpx
from typing import Optional, List, Dict, Any
from tenacity import retry, stop_after_attempt, wait_exponential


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

        import logging
        logger = logging.getLogger(__name__)
        
        messages = []
        
        # КРИТИЧЕСКАЯ ПРОВЕРКА system_prompt
        logger.info(f"LLMService.generate_text вызван:")
        logger.info(f"  - system_prompt is None: {system_prompt is None}")
        logger.info(f"  - system_prompt пустой: {not system_prompt or not system_prompt.strip()}")
        logger.info(f"  - system_prompt тип: {type(system_prompt)}")
        if system_prompt:
            logger.info(f"  - system_prompt длина: {len(system_prompt)}")
            logger.info(f"  - system_prompt первые 200 символов: {system_prompt[:200]}...")
        
        if system_prompt and system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt})
            logger.info(f"LLMService: ✅ System prompt ДОБАВЛЕН в messages (длина: {len(system_prompt)} символов)")
            logger.info(f"LLMService: System prompt (первые 200 символов): {system_prompt[:200]}...")
        else:
            logger.error(f"LLMService: ❌ System prompt НЕ передан или пустой!")
            logger.error(f"  - system_prompt значение: {repr(system_prompt)}")
        
        messages.append({"role": "user", "content": prompt})
        
        logger.info(f"LLMService: Отправка запроса к модели {model_name} с {len(messages)} сообщениями")
        
        # Проверяем структуру messages перед отправкой
        system_messages = [m for m in messages if m.get("role") == "system"]
        user_messages = [m for m in messages if m.get("role") == "user"]
        logger.info(f"LLMService: Messages структура - system: {len(system_messages)}, user: {len(user_messages)}")
        
        if len(system_messages) == 0:
            logger.error("LLMService: ❌❌❌ КРИТИЧЕСКАЯ ОШИБКА: В messages НЕТ system сообщения!")
        else:
            logger.info(f"LLMService: ✅ System message присутствует в messages")

        payload = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens

        async with httpx.AsyncClient(timeout=120.0) as client:
            # КРИТИЧЕСКОЕ ЛОГИРОВАНИЕ: выводим ВЕСЬ payload (кроме API ключа)
            import json
            logger.info("=" * 50)
            logger.info("LLMService: ФИНАЛЬНЫЙ PAYLOAD ПЕРЕД ОТПРАВКОЙ:")
            logger.info(f"  - model: {payload.get('model')}")
            logger.info(f"  - temperature: {payload.get('temperature')}")
            logger.info(f"  - max_tokens: {payload.get('max_tokens')}")
            logger.info(f"  - messages count: {len(payload.get('messages', []))}")
            
            for i, msg in enumerate(payload.get('messages', [])):
                role = msg.get('role')
                content = msg.get('content', '')
                content_preview = content[:300] if len(content) > 300 else content
                logger.info(f"  - Message {i}: role={role}, content_length={len(content)}")
                logger.info(f"    Content preview: {content_preview}...")
            
            # Проверяем наличие system message
            has_system = any(m.get('role') == 'system' for m in payload.get('messages', []))
            logger.info(f"  - HAS SYSTEM MESSAGE: {has_system}")
            logger.info("=" * 50)
            
            # Также выводим в stdout для гарантии
            print("=" * 50)
            print("LLMService: ФИНАЛЬНЫЙ PAYLOAD:")
            print(f"  - model: {payload.get('model')}")
            print(f"  - messages count: {len(payload.get('messages', []))}")
            print(f"  - HAS SYSTEM MESSAGE: {has_system}")
            for i, msg in enumerate(payload.get('messages', [])):
                print(f"  - Message {i}: role={msg.get('role')}, length={len(msg.get('content', ''))}")
            print("=" * 50)
            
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
                logger.info(f"LLMService: Получен ответ длиной {len(result)} символов")
                return result
            else:
                logger.error(f"LLMService: Невалидный ответ от API: {data}")
                raise ValueError("Invalid response from Polza.AI API")

