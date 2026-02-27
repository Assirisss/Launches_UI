"""Service for Brand Voice (Style of Voice) analysis and storage."""

import uuid
import json
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime

from backend.app.services.expert_service import get_pool
from backend.app.services.llm_service import LLMService

logger = logging.getLogger(__name__)

BRAND_VOICE_SYSTEM_PROMPT = """Ты — эксперт по анализу стиля текста и бренд-стратегии.
Проанализируй представленные посты и сформируй Brand DNA — полный профиль стиля автора.

Верни ТОЛЬКО валидный JSON (без markdown-обёртки) со следующими полями:
- tone (str): общий тон (напр. "дружелюбный и экспертный", "провокационный", "вдохновляющий")
- formality (str): уровень формальности ("разговорный", "полуформальный", "формальный")
- emotionality (str): эмоциональность ("сдержанный", "эмоциональный", "страстный")
- vocabulary (list[str]): характерные слова и выражения автора (5-15 шт)
- sentence_style (str): стиль предложений ("короткие рубленые", "развёрнутые", "микс")
- hooks (list[str]): типичные приёмы захвата внимания (3-5 шт)
- cta_style (str): стиль призывов к действию
- topics (list[str]): ключевые темы (3-7)
- audience (str): предполагаемая целевая аудитория
- unique_traits (list[str]): уникальные стилистические черты (3-5)
- summary (str): краткое описание стиля в 2-3 предложениях"""


async def init_brand_voice_table():
    """Create brand_voice table if it doesn't exist."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS brand_voice (
                id VARCHAR(255) PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                name VARCHAR(255) NOT NULL DEFAULT 'Мой стиль',
                source_posts TEXT NOT NULL,
                brand_dna JSONB,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )
        ''')
        await conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_brand_voice_user_id ON brand_voice(user_id)
        ''')
    logger.info("brand_voice table initialized")


async def get_all_brand_voices(user_id: str) -> List[Dict[str, Any]]:
    """Get all Brand DNA entries for a user, newest first."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            '''SELECT id, user_id, name, source_posts, brand_dna,
                      created_at, updated_at
               FROM brand_voice
               WHERE user_id = $1
               ORDER BY updated_at DESC''',
            user_id
        )
        results = []
        for row in rows:
            result = dict(row)
            if isinstance(result.get('brand_dna'), str):
                result['brand_dna'] = json.loads(result['brand_dna'])
            if result.get('created_at'):
                result['created_at'] = result['created_at'].isoformat()
            if result.get('updated_at'):
                result['updated_at'] = result['updated_at'].isoformat()
            results.append(result)
        return results


async def get_brand_voice_by_id(brand_voice_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    """Get a single Brand Voice profile by ID (with multi-tenancy filter)."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            '''SELECT id, user_id, name, source_posts, brand_dna,
                      created_at, updated_at
               FROM brand_voice
               WHERE id = $1 AND user_id = $2''',
            brand_voice_id, user_id
        )
        if not row:
            return None
        result = dict(row)
        if isinstance(result.get('brand_dna'), str):
            result['brand_dna'] = json.loads(result['brand_dna'])
        if result.get('created_at'):
            result['created_at'] = result['created_at'].isoformat()
        if result.get('updated_at'):
            result['updated_at'] = result['updated_at'].isoformat()
        return result


def format_brand_dna_for_prompt(brand_dna: Dict[str, Any]) -> str:
    """Format brand_dna dict into a text block for the system prompt."""
    lines = ["\n\n=== СТИЛЬ НАПИСАНИЯ (Brand Voice) ==="]

    field_labels = {
        "tone": "Тон",
        "formality": "Формальность",
        "emotionality": "Эмоциональность",
        "sentence_style": "Стиль предложений",
        "cta_style": "Стиль призывов к действию",
        "audience": "Целевая аудитория",
        "summary": "Общее описание стиля",
    }

    list_field_labels = {
        "vocabulary": "Характерные слова и выражения",
        "hooks": "Приёмы захвата внимания",
        "topics": "Ключевые темы",
        "unique_traits": "Уникальные стилистические черты",
    }

    for key, label in field_labels.items():
        value = brand_dna.get(key)
        if value:
            lines.append(f"- {label}: {value}")

    for key, label in list_field_labels.items():
        value = brand_dna.get(key)
        if value and isinstance(value, list):
            lines.append(f"- {label}: {', '.join(str(v) for v in value)}")

    lines.append("\nВАЖНО: Пиши пост СТРОГО в описанном выше стиле.")
    return "\n".join(lines)


async def save_brand_voice(
    user_id: str,
    name: str,
    source_posts: str,
    brand_dna: dict
) -> Dict[str, Any]:
    """Create a new Brand DNA entry for a user."""
    pool = await get_pool()
    now = datetime.utcnow()
    row_id = str(uuid.uuid4())
    brand_dna_json = json.dumps(brand_dna, ensure_ascii=False)

    async with pool.acquire() as conn:
        await conn.execute(
            '''INSERT INTO brand_voice (id, user_id, name, source_posts, brand_dna, created_at, updated_at)
               VALUES ($1, $2, $3, $4, $5, $6, $7)''',
            row_id, user_id, name, source_posts, brand_dna_json, now, now
        )

    return {
        "id": row_id,
        "user_id": user_id,
        "name": name,
        "source_posts": source_posts,
        "brand_dna": brand_dna,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }


async def delete_brand_voice(brand_voice_id: str, user_id: str) -> bool:
    """Delete a Brand DNA entry. Returns True if deleted, False if not found."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            'DELETE FROM brand_voice WHERE id = $1 AND user_id = $2',
            brand_voice_id, user_id
        )
        return result == 'DELETE 1'


async def analyze_brand_voice(source_posts: str) -> dict:
    """Send posts to LLM and get Brand DNA JSON back."""
    llm = LLMService()

    response = await llm.generate_text(
        prompt=f"Вот посты для анализа:\n\n{source_posts}",
        system_prompt=BRAND_VOICE_SYSTEM_PROMPT,
        temperature=0.3,
    )

    # Strip markdown code fences if present
    text = response.strip()
    if text.startswith("```"):
        # Remove first line (```json or ```)
        lines = text.split("\n", 1)
        text = lines[1] if len(lines) > 1 else ""
        if text.endswith("```"):
            text = text[:-3].strip()

    brand_dna = json.loads(text)
    return brand_dna
