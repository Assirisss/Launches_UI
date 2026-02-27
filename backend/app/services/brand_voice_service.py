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

ВАЖНО: Каждое поле должно быть заполнено СОДЕРЖАТЕЛЬНО и КОНКРЕТНО, а не формально.
Не пиши абстрактные характеристики — давай точные описания с деталями из текстов.

Верни ТОЛЬКО валидный JSON (без markdown-обёртки) со следующими полями:

- tone (str): общий тон автора. Не просто одно слово — опиши нюансы.
  Пример: "экспертный с элементами провокации, автор позиционирует себя как инсайдера, который делится закулисной правдой"

- formality (str): уровень формальности ("разговорный", "полуформальный", "формальный").
  Пример: "полуформальный — профессиональная лексика, но с разговорными вставками и обращением на ты"

- emotionality (str): эмоциональность и как она проявляется.
  Пример: "умеренно эмоциональный — страсть проявляется через категоричные утверждения и восклицания, но без сентиментальности"

- vocabulary (list[str]): характерные слова, фразы и обороты автора (8-15 шт).
  Включай не только отдельные слова, но и фирменные обороты.
  Пример: ["давайте честно", "ключевой момент", "по факту", "это работает, потому что...", "и вот тут начинается"]

- sentence_style (str): стиль и ритм предложений — длина, структура, характерные приёмы.
  Пример: "чередование коротких рубленых фраз (1-3 слова) с развёрнутыми объяснениями. Часто использует парцелляцию — разбивает одну мысль на несколько коротких предложений"

- hooks (list[str]): типичные приёмы захвата внимания в начале постов (3-5 шт).
  Пример: ["провокационное утверждение-вызов", "статистика или факт, который удивляет", "прямой вопрос к читателю"]

- cta_style (str): стиль призывов к действию — как автор мотивирует.
  Пример: "мягкий призыв через вопрос: 'А вы как считаете?', 'Напишите в комментариях'. Без агрессивных продаж"

- topics (list[str]): ключевые темы и сфера экспертизы (3-7).
  Пример: ["контент-маркетинг", "продвижение экспертов", "стратегия личного бренда"]

- audience (str): предполагаемая целевая аудитория — кто эти люди, их уровень.
  Пример: "предприниматели и эксперты с опытом 2-5 лет, которые уже пробовали продвигаться, но не получили результат"

- unique_traits (list[str]): уникальные стилистические черты автора (3-5).
  Пример: ["использует метафоры из повседневной жизни", "ломает шаблоны через 'а теперь забудьте всё, что я сказал'", "структурирует через нумерованные списки"]

- summary (str): краткий портрет стиля в 2-3 предложениях. Это должно звучать как описание живого автора.
  Пример: "Экспертный стиль с провокационным началом — автор любит разрушать мифы и давать закулисную правду. Пишет энергично, чередуя короткие удары с подробными разборами. Обращается к читателю как к равному, но более опытному коллеге."

- example_fragments (list[str]): 3-5 ДОСЛОВНЫХ фрагментов из постов (1-2 предложения каждый), которые лучше всего демонстрируют уникальный стиль автора. Бери самые характерные, «вкусные» цитаты.

Пример итогового JSON:
{
  "tone": "экспертный с элементами провокации, автор позиционирует себя как инсайдера",
  "formality": "полуформальный — профессиональная лексика с разговорными вставками",
  "emotionality": "умеренно эмоциональный — страсть через категоричность, без сентиментальности",
  "vocabulary": ["давайте честно", "ключевой момент", "по факту", "работает потому что", "и вот тут"],
  "sentence_style": "чередование коротких рубленых фраз с развёрнутыми объяснениями, парцелляция",
  "hooks": ["провокационное утверждение-вызов", "неожиданная статистика", "прямой вопрос к читателю"],
  "cta_style": "мягкий призыв через вопрос, без агрессивных продаж",
  "topics": ["контент-маркетинг", "личный бренд", "продвижение экспертов"],
  "audience": "предприниматели и эксперты с опытом, ищущие системный подход к продвижению",
  "unique_traits": ["метафоры из повседневности", "ломает шаблоны через антитезу", "нумерованные списки"],
  "summary": "Экспертный стиль с провокационным началом. Энергичное чередование коротких ударов с разборами. Обращается как к равному коллеге.",
  "example_fragments": [
    "Давайте честно: 90% контент-планов — это красивые таблички, которые никто не соблюдает.",
    "И вот тут начинается магия. Не та, которую продают на марафонах за 990 рублей.",
    "Три вещи, которые я бы сделал иначе, если бы начинал сегодня."
  ]
}"""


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

    # Summary first — общий портрет стиля
    summary = brand_dna.get("summary")
    if summary:
        lines.append(f"\nОбщий портрет стиля: {summary}")

    field_labels = {
        "tone": "Тон",
        "formality": "Формальность",
        "emotionality": "Эмоциональность",
        "sentence_style": "Стиль предложений",
        "cta_style": "Стиль призывов к действию",
        "audience": "Целевая аудитория",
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

    # Example fragments — дословные цитаты стиля
    fragments = brand_dna.get("example_fragments")
    if fragments and isinstance(fragments, list):
        lines.append("\nПримеры авторского стиля (дословные фрагменты):")
        for i, frag in enumerate(fragments, 1):
            lines.append(f'  {i}. «{frag}»')

    lines.append("\nВАЖНО: Пиши пост СТРОГО в описанном выше стиле. Имитируй лексику, ритм и структуру автора.")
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


async def update_brand_voice(
    brand_voice_id: str,
    user_id: str,
    name: Optional[str] = None,
    brand_dna: Optional[dict] = None,
) -> Optional[Dict[str, Any]]:
    """Update name and/or brand_dna of an existing Brand Voice profile."""
    pool = await get_pool()
    now = datetime.utcnow()

    sets = ["updated_at = $3"]
    params: list = [brand_voice_id, user_id, now]
    idx = 4

    if name is not None:
        sets.append(f"name = ${idx}")
        params.append(name)
        idx += 1

    if brand_dna is not None:
        sets.append(f"brand_dna = ${idx}")
        params.append(json.dumps(brand_dna, ensure_ascii=False))
        idx += 1

    query = f"UPDATE brand_voice SET {', '.join(sets)} WHERE id = $1 AND user_id = $2"

    async with pool.acquire() as conn:
        result = await conn.execute(query, *params)
        if result != 'UPDATE 1':
            return None

    return await get_brand_voice_by_id(brand_voice_id, user_id)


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
