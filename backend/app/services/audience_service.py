"""Service for audience analysis — subscribers, questionnaire templates, answers, and LLM reports."""
import uuid
import json
import logging
from datetime import datetime
from typing import Optional, List, Dict

from backend.app.services.expert_service import get_pool

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Table initialization
# ---------------------------------------------------------------------------

async def init_audience_tables():
    """Create audience-related tables if they don't exist."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS audience_subscribers (
                id VARCHAR(255) PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                name TEXT NOT NULL,
                contact TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_audience_subscribers_user_id
            ON audience_subscribers(user_id)
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS audience_questionnaire_template (
                id VARCHAR(255) PRIMARY KEY,
                user_id VARCHAR(255) UNIQUE NOT NULL,
                title TEXT NOT NULL DEFAULT 'Анкета подписчика',
                questions JSONB NOT NULL DEFAULT '[]',
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS audience_answers (
                id VARCHAR(255) PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                subscriber_id VARCHAR(255) NOT NULL REFERENCES audience_subscribers(id) ON DELETE CASCADE,
                answers JSONB NOT NULL DEFAULT '{}',
                call_notes TEXT,
                filled_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_audience_answers_user_id
            ON audience_answers(user_id)
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_audience_answers_subscriber_id
            ON audience_answers(subscriber_id)
        """)

    logger.info("Audience tables initialized")


# ---------------------------------------------------------------------------
# Subscribers CRUD
# ---------------------------------------------------------------------------

async def create_subscriber(user_id: str, name: str, contact: Optional[str] = None, notes: Optional[str] = None) -> dict:
    pool = await get_pool()
    now = datetime.utcnow()
    sub_id = str(uuid.uuid4())
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO audience_subscribers (id, user_id, name, contact, notes, created_at, updated_at)
               VALUES ($1, $2, $3, $4, $5, $6, $7)""",
            sub_id, user_id, name, contact, notes, now, now,
        )
    return {
        "id": sub_id, "user_id": user_id, "name": name,
        "contact": contact, "notes": notes, "has_answers": False,
        "created_at": now, "updated_at": now,
    }


async def get_subscribers(user_id: str) -> List[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT s.*,
                      CASE WHEN a.id IS NOT NULL THEN true ELSE false END AS has_answers
               FROM audience_subscribers s
               LEFT JOIN audience_answers a ON a.subscriber_id = s.id
               WHERE s.user_id = $1
               ORDER BY s.created_at DESC""",
            user_id,
        )
    return [
        {**dict(r), "has_answers": r["has_answers"]}
        for r in rows
    ]


async def update_subscriber(sub_id: str, user_id: str, name: Optional[str] = None, contact: Optional[str] = None, notes: Optional[str] = None) -> Optional[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        existing = await conn.fetchrow(
            "SELECT * FROM audience_subscribers WHERE id = $1 AND user_id = $2", sub_id, user_id
        )
        if not existing:
            return None
        new_name = name if name is not None else existing["name"]
        new_contact = contact if contact is not None else existing["contact"]
        new_notes = notes if notes is not None else existing["notes"]
        now = datetime.utcnow()
        await conn.execute(
            """UPDATE audience_subscribers SET name=$1, contact=$2, notes=$3, updated_at=$4
               WHERE id=$5 AND user_id=$6""",
            new_name, new_contact, new_notes, now, sub_id, user_id,
        )
        # Check if has answers
        ans = await conn.fetchrow(
            "SELECT id FROM audience_answers WHERE subscriber_id = $1", sub_id
        )
    return {
        "id": sub_id, "user_id": user_id, "name": new_name,
        "contact": new_contact, "notes": new_notes,
        "has_answers": ans is not None,
        "created_at": existing["created_at"], "updated_at": now,
    }


async def delete_subscriber(sub_id: str, user_id: str) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM audience_subscribers WHERE id = $1 AND user_id = $2", sub_id, user_id
        )
    return result == "DELETE 1"


# ---------------------------------------------------------------------------
# Questionnaire Template (one per user — upsert)
# ---------------------------------------------------------------------------

async def get_template(user_id: str) -> Optional[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM audience_questionnaire_template WHERE user_id = $1", user_id
        )
    if not row:
        return None
    data = dict(row)
    if isinstance(data["questions"], str):
        data["questions"] = json.loads(data["questions"])
    return data


async def upsert_template(user_id: str, title: str, questions: list) -> dict:
    pool = await get_pool()
    now = datetime.utcnow()
    template_id = str(uuid.uuid4())
    questions_json = json.dumps(questions, ensure_ascii=False)
    async with pool.acquire() as conn:
        existing = await conn.fetchrow(
            "SELECT id FROM audience_questionnaire_template WHERE user_id = $1", user_id
        )
        if existing:
            template_id = existing["id"]
            await conn.execute(
                """UPDATE audience_questionnaire_template
                   SET title=$1, questions=$2, updated_at=$3
                   WHERE user_id=$4""",
                title, questions_json, now, user_id,
            )
            row = await conn.fetchrow(
                "SELECT * FROM audience_questionnaire_template WHERE id = $1", template_id
            )
        else:
            await conn.execute(
                """INSERT INTO audience_questionnaire_template (id, user_id, title, questions, created_at, updated_at)
                   VALUES ($1, $2, $3, $4, $5, $6)""",
                template_id, user_id, title, questions_json, now, now,
            )
            row = await conn.fetchrow(
                "SELECT * FROM audience_questionnaire_template WHERE id = $1", template_id
            )
    data = dict(row)
    if isinstance(data["questions"], str):
        data["questions"] = json.loads(data["questions"])
    return data


# ---------------------------------------------------------------------------
# Answers (one record per subscriber — upsert)
# ---------------------------------------------------------------------------

async def get_answers(user_id: str, subscriber_id: str) -> Optional[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM audience_answers WHERE subscriber_id = $1 AND user_id = $2",
            subscriber_id, user_id,
        )
    if not row:
        return None
    data = dict(row)
    if isinstance(data["answers"], str):
        data["answers"] = json.loads(data["answers"])
    return data


async def upsert_answers(user_id: str, subscriber_id: str, answers: dict, call_notes: Optional[str] = None) -> dict:
    pool = await get_pool()
    now = datetime.utcnow()
    answers_json = json.dumps(answers, ensure_ascii=False)
    async with pool.acquire() as conn:
        # Verify subscriber belongs to user
        sub = await conn.fetchrow(
            "SELECT id FROM audience_subscribers WHERE id = $1 AND user_id = $2",
            subscriber_id, user_id,
        )
        if not sub:
            raise ValueError("Subscriber not found")

        existing = await conn.fetchrow(
            "SELECT id FROM audience_answers WHERE subscriber_id = $1 AND user_id = $2",
            subscriber_id, user_id,
        )
        if existing:
            ans_id = existing["id"]
            await conn.execute(
                """UPDATE audience_answers SET answers=$1, call_notes=$2, updated_at=$3
                   WHERE id=$4""",
                answers_json, call_notes, now, ans_id,
            )
        else:
            ans_id = str(uuid.uuid4())
            await conn.execute(
                """INSERT INTO audience_answers (id, user_id, subscriber_id, answers, call_notes, filled_at, updated_at)
                   VALUES ($1, $2, $3, $4, $5, $6, $7)""",
                ans_id, user_id, subscriber_id, answers_json, call_notes, now, now,
            )
        row = await conn.fetchrow("SELECT * FROM audience_answers WHERE id = $1", ans_id)
    data = dict(row)
    if isinstance(data["answers"], str):
        data["answers"] = json.loads(data["answers"])
    return data


# ---------------------------------------------------------------------------
# LLM Analysis
# ---------------------------------------------------------------------------

async def analyze_audience(user_id: str) -> dict:
    """Collect all subscriber data and generate an audience report via LLM."""
    from backend.app.services.llm_service import LLMService

    pool = await get_pool()
    async with pool.acquire() as conn:
        # Get template
        tmpl = await conn.fetchrow(
            "SELECT * FROM audience_questionnaire_template WHERE user_id = $1", user_id
        )
        if not tmpl:
            raise ValueError("Шаблон анкеты не создан")

        questions_raw = tmpl["questions"]
        if isinstance(questions_raw, str):
            questions_raw = json.loads(questions_raw)

        # Get all subscribers with answers
        rows = await conn.fetch(
            """SELECT s.name, s.contact, s.notes, a.answers, a.call_notes
               FROM audience_subscribers s
               JOIN audience_answers a ON a.subscriber_id = s.id AND a.user_id = s.user_id
               WHERE s.user_id = $1""",
            user_id,
        )

    if not rows:
        raise ValueError("Нет заполненных анкет для анализа")

    # Build question map
    q_map = {q["id"]: q["text"] for q in questions_raw}
    questions_text = "\n".join(f"- {q['text']}" for q in questions_raw)

    # Build subscriber data block
    subscriber_blocks = []
    for r in rows:
        answers_data = r["answers"]
        if isinstance(answers_data, str):
            answers_data = json.loads(answers_data)

        answers_lines = []
        for qid, answer in answers_data.items():
            q_text = q_map.get(qid, qid)
            answers_lines.append(f"  В: {q_text}\n  О: {answer}")

        block = f"Имя: {r['name']}"
        if r["contact"]:
            block += f"\nКонтакт: {r['contact']}"
        if r["notes"]:
            block += f"\nЗаметки: {r['notes']}"
        block += "\nОтветы:\n" + "\n".join(answers_lines)
        if r["call_notes"]:
            block += f"\nЗаметки по созвону: {r['call_notes']}"
        subscriber_blocks.append(block)

    subscribers_text = "\n\n---\n\n".join(subscriber_blocks)

    prompt = f"""Ты — маркетолог-аналитик. Проанализируй аудиторию продюсера на основе анкет {len(rows)} подписчиков.

Вопросы анкеты:
{questions_text}

Данные подписчиков:

{subscribers_text}

Составь структурированный отчёт:
1. Портрет аудитории (демография, интересы, боли)
2. Ключевые паттерны и инсайты
3. Сегменты аудитории
4. Рекомендации для контента и офферов"""

    llm = LLMService()
    report = await llm.generate_text(
        prompt=prompt,
        system_prompt="Ты опытный маркетолог-аналитик, специализирующийся на анализе целевой аудитории для продюсеров онлайн-запусков. Отвечай структурированно и по делу.",
        temperature=0.7,
    )

    return {"report": report, "subscribers_analyzed": len(rows)}
