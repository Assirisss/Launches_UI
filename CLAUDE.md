---
description: 
alwaysApply: true
---

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Launches UI** - Full-featured SaaS platform for product launch producers (Russian-language). Combines AI-powered expert analysis, content generation, document management, and knowledge base (RAG) functionality.

**Tech Stack**: FastAPI (Python 3.12) + React 18 + PostgreSQL + Qdrant + Docker

## Development Commands

### Local Development (Recommended)

```bash
# Quick start - runs both frontend and backend
./dev.sh

# Backend only (FastAPI)
poetry install
poetry run uvicorn backend.app.main:app --reload
# API: http://localhost:8000
# Docs: http://localhost:8000/docs

# Frontend only (React + Vite)
cd frontend
npm install
npm run dev
# UI: http://localhost:5173
```

### Docker (Production-like)

```bash
# Build and start all services
docker compose up -d --build

# View logs
docker compose logs -f launches-ui
docker compose logs -f postgres

# Restart single service
docker compose restart launches-ui

# Stop everything
docker compose down

# Reset database (DESTRUCTIVE)
docker compose down -v
```

### Testing & Debugging

```bash
# Check health of all services
curl http://localhost:8000/health

# View database
docker exec -it postgres psql -U launches_user -d launches_db

# Query Qdrant collections
curl http://localhost:6333/collections

# Check LightRAG status
curl http://localhost:9621/status
```

## Architecture

### Critical Files Structure

```
backend/app/
├── main.py                      # FastAPI entry point, router registration
├── routers/                     # API endpoints (28 routers)
│   ├── admin.py                 # System prompts, user management
│   ├── audience.py              # Audience subscribers, questionnaires, answers
│   ├── auth.py                  # Registration, login, JWT
│   ├── auto_search.py           # Auto-search channels & folders
│   ├── books.py                 # RAG document library
│   ├── brand_voice.py           # Brand voice profiles
│   ├── content_plan.py          # Content calendar
│   ├── data.py                  # Data export/import
│   ├── experts.py               # Expert CRUD, Telegram parsing, AI analysis
│   ├── extract.py               # Content extraction
│   ├── folders.py               # Expert folder management
│   ├── funnel.py                # Sales funnel contacts
│   ├── grammar.py               # Grammar checking
│   ├── groups.py                # Expert groups
│   ├── health.py                # Health check endpoint
│   ├── lightrag.py              # LightRAG proxy with workspace isolation
│   ├── materials.py             # File materials management
│   ├── objections.py            # Objection handling
│   ├── offers.py                # Offer generation
│   ├── posts.py                 # Post generation
│   ├── settings.py              # User settings
│   ├── telegram_auth.py         # Telegram authorization
│   ├── telegram_bot.py          # Survey bot management
│   ├── todos.py                 # Workspace todos
│   ├── transcription.py         # WebSocket audio/video transcription
│   ├── trends.py                # Trend topics & channels
│   ├── usage.py                 # API usage tracking & quotas
│   └── video_unpack.py          # Video unpacking
├── services/                    # Business logic layer (30+ services)
│   ├── llm_service.py           # DeepSeek LLM client (global API key from env)
│   ├── telegram_parser.py       # Telethon channel scraping
│   ├── telegram_bot_service.py  # Bot management, file sending, surveys
│   ├── transcription_processor.py # Audio/video pipeline with RunPod
│   ├── qdrant_service.py        # Vector database operations
│   ├── expert_service.py        # PostgreSQL CRUD (raw asyncpg, no ORM)
│   └── user_service.py          # Multi-tenancy, roles (user/admin/super_admin)
├── models/                      # Pydantic data models
└── core/
    ├── config.py                # Settings, env vars, CORS
    ├── security.py              # JWT, bcrypt password hashing
    └── dependencies.py          # FastAPI Depends: get_current_user, get_current_active_admin,
                                 #   get_current_active_pro_or_admin, require_super_admin,
                                 #   get_current_user_optional, make_quota_dependency

telegram_bot_worker/             # Separate service for Telegram bot polling
├── main.py                      # Entry point, FastAPI control API (port 8001)
├── bot_manager.py               # Bot lifecycle, polling with retry/backoff
├── database_sync.py             # Periodic sync from main DB (bots, materials)
├── handlers/                    # aiogram 3 message handlers
│   ├── survey.py                # Survey flow logic
│   └── common.py                # Start command, completion media
├── api/
│   └── control.py               # /health, /bots/sync, /bots/{id}/start|stop
└── models.py                    # Pydantic models for worker API
```

### Multi-Tenancy Pattern

**All data is isolated per user**:

1. **PostgreSQL**: Every table has `user_id` column + WHERE clause filtering
2. **Qdrant**: `user_id` in payload + Filter in all queries
3. **LightRAG**: `X-Workspace: {user_id}` header → ContextVar namespace isolation
4. **File Storage**: `{user_id}/` subdirectories

### Authentication Flow

```
POST /auth/register → email verification code sent
POST /auth/verify → JWT token issued (30 days default)
All requests → Authorization: Bearer <token> → Depends(get_current_user)
```

**Important**: First registered user automatically becomes `admin`.

### Database Schema (PostgreSQL)

Tables (all have `user_id` for multi-tenancy):

**Core:**
- `users` - Auth, roles (user/pro/admin/super_admin), email verification
- `user_settings` - User preferences
- `system_prompts` - Admin-configurable prompts
- `login_attempts` - Rate limiting for auth
- `password_reset_codes` - Password reset flow
- `email_verification_codes` - Email verification flow

**Experts & Content:**
- `experts` - Expert profiles with `telegram_posts` JSONB field, analysis fields
- `folders` - Expert folder organization
- `groups` - Expert groups
- `content_plan_posts` - Content calendar entries
- `offers` - Generated offers archive
- `materials` - File metadata
- `brand_voice` - Brand voice profiles
- `workspace_todos` - Todo items

**Audience:**
- `audience_subscribers` - Audience subscriber profiles
- `audience_questionnaire_template` - Questionnaire templates
- `audience_answers` - Questionnaire responses

**Telegram Bots:**
- `telegram_bots` - Survey bot configurations (encrypted tokens)
- `bot_questions` - Survey questions
- `bot_question_options` - Answer options for questions
- `bot_responses` - User responses to surveys

**Auto-Search & Trends:**
- `auto_search_channels` - Monitored Telegram channels
- `auto_search_folders` - Auto-search folder organization
- `trend_topics` - Trend topic tracking
- `trend_channels` - Channels for trend monitoring
- `trend_posts` - Collected trend posts

**Usage & Funnel:**
- `api_usage` - API call tracking
- `usage_limits` - Quota limits per user/role
- `funnel_contacts` - Sales funnel contacts

**No ORM** - Raw SQL via `asyncpg` connection pool.

### Qdrant Collections

Vector size: 3072 (text-embedding-3-large), Distance: Cosine

1. `books_posts` - Documents for post generation
2. `books_objections` - Documents for objection handling
3. `books_offers` - Documents for offer generation
4. `transcriptions` - Audio/video transcription results

## Key Integrations

### DeepSeek (LLM) & Polza.AI (Embeddings)

**Global API keys** from environment variables (NOT per-user):
- **LLM**: `DEEPSEEK_API_KEY` + `DEEPSEEK_API_URL` → `LLMService()` reads from env automatically
- **Embeddings**: `POLZA_AI_API_KEY` → `EmbeddingService()` reads from env, model `text-embedding-3-large` (3072 dim)

```python
# No per-user key management needed — just call the service:
from backend.app.services.llm_service import LLMService
llm_service = LLMService()
result = await llm_service.chat(...)
```

### RunPod (Audio Transcription)

**Pattern**: Serverless Whisper via HTTP polling

```python
# 1. Create job (POST /v2/{endpoint}/run)
# 2. Poll status (GET /v2/{endpoint}/status/{job_id})
# 3. Handle COMPLETED/FAILED/IN_QUEUE/IN_PROGRESS
# 4. Retry logic for cold start errors (CUDA failures)
```

**Workflow** (WebSocket progress updates):
- STAGE_0: Extract audio from video (ffmpeg) - if video file
- STAGE_1: Split into <9MB chunks - if large file
- STAGE_2: Parallel transcription via RunPod
- STAGE_3: Merge results → Save to Qdrant

### LightRAG (Advanced RAG)

Separate Docker service with workspace isolation:

```
Backend → adds X-Workspace: {user_id} header → LightRAG → ContextVar isolation
```

Each user gets isolated graph database + vector search namespace.

### Telegram

**Telethon** (channel parsing): Per-user sessions `telegram_session_{user_id}`.
- Parse last 6 months of channel posts, top 50 by engagement
- Store in `experts.telegram_posts` as JSONB

**aiogram 3** (survey bots via `telegram-worker` service):
- Separate Docker service (`telegram_bot_worker/`)
- Polls Telegram API for bot updates, runs survey flows
- Syncs bot configs + materials from main DB every 30s
- Sends completion media (files/images) after survey
- Bot tokens encrypted with Fernet (`BOT_TOKEN_ENCRYPTION_KEY`)
- Polling has exponential backoff retry (5 attempts, max 60s delay)
- Control API on port 8001: `/health`, `/bots/sync`, `/bots/{id}/start|stop`

## Common Workflows

### Adding New API Endpoint

1. Create router in `backend/app/routers/your_feature.py`:
   ```python
   from fastapi import APIRouter, Depends
   from backend.app.core.dependencies import get_current_user

   router = APIRouter(prefix="/your-feature", tags=["YourFeature"])

   @router.post("/action")
   async def do_action(current_user: dict = Depends(get_current_user)):
       user_id = current_user["id"]
       # ... business logic in services/
   ```

2. Register in `backend/app/main.py`:
   ```python
   from backend.app.routers.your_feature import router as your_feature_router
   app.include_router(your_feature_router, prefix=settings.api_v1_prefix)
   ```

3. Add service logic in `backend/app/services/your_feature_service.py`

4. Define models in `backend/app/models/your_feature.py`

5. Frontend: Add API call in `frontend/src/api/` and component in `frontend/src/components/`

### Adding Database Table

Update relevant service's `init_*_table()` function:

```python
async def init_your_table():
    async with pool.acquire() as conn:
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS your_table (
                id VARCHAR(255) PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT NOW(),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')
```

Tables auto-create on app startup. No migrations - use `DO $$ BEGIN ... END $$` for schema changes.

## Important Patterns

### Error Handling

- Use FastAPI `HTTPException` with appropriate status codes
- Frontend shows user-friendly messages from `err.response?.data?.detail`
- Common codes:
  - 401: Invalid/expired JWT
  - 403: Permission denied
  - 404: Resource not found
  - 429: Rate limiting / quota exceeded

### WebSocket Pattern (Transcription)

```python
# 1. Client uploads file → POST /api/v1/transcription/start → returns task_id
# 2. Client connects → WS /api/v1/transcription/ws/{task_id}
# 3. Server sends progress updates:
#    {"type": "progress", "stage": "STAGE_0", "progress_percent": 25, ...}
# 4. Server sends final result:
#    {"type": "completed", "result": {"text": "..."}} OR
#    {"type": "error", "error": "..."}
```

### Service Layer Pattern

- **Routers**: Handle HTTP (validation, auth, serialization)
- **Services**: Business logic, external API calls, database operations
- **Models**: Pydantic schemas for validation and documentation
- Clean separation: routers never contain business logic

## Environment Variables

### Required for Production

```bash
# Generate with: openssl rand -hex 32
JWT_SECRET=<32-byte-hex>
POSTGRES_PASSWORD=<strong-password>
BOT_TOKEN_ENCRYPTION_KEY=<base64-fernet-key>

# LLM (DeepSeek)
DEEPSEEK_API_KEY=<your-key>
DEEPSEEK_API_URL=https://api.deepseek.com

# Embeddings (Polza.AI)
POLZA_AI_API_KEY=<your-key>

# Get from https://my.telegram.org/apps
TELEGRAM_API_ID=<your-id>
TELEGRAM_API_HASH=<your-hash>

# Get from RunPod dashboard
RUNPOD_ENDPOINT_ID=<endpoint-id>
RUNPOD_API_KEY=<api-key>

# Production domains (comma-separated)
CORS_ORIGINS=https://yourdomain.com,https://www.yourdomain.com
```

### User-Specific (NOT in .env)

- **Telegram sessions**: Auto-created per user when they authorize

See `.env.example` for full list.

## Docker Services

**Two docker-compose files**:
- `docker-compose.yml` — production (nginx, SSL, internal network)
- `docker-compose.dev.yml` — local development (ports exposed, no nginx)

```yaml
# Production (docker-compose.yml)
launches-ui:       # Main app (port 8000, internal only)
telegram-worker:   # Telegram bot polling (port 8001, internal only)
postgres:          # Database (port 5432, internal)
qdrant:            # Vector DB (port 6333, internal)
lightrag:          # RAG service (port 9621, internal)
nginx:             # Reverse proxy (ports 80/443, public)
certbot:           # SSL auto-renewal
```

All services on internal Docker network. Only nginx exposed to public.

**IMPORTANT**: For local dev always use `docker compose -f docker-compose.dev.yml`. The production `docker-compose.yml` does NOT expose ports externally (only via nginx).

## Known Issues & Gotchas

### Hybrid Architecture

**Current state** (from ARCHITECTURE_NOTES.md):
- Entry point: `backend.app.main:app` (modular, NEW)
- Some legacy code migrated from old monolithic `main.py`
- All new features MUST use modular router structure
- Do NOT edit old monolithic files

### WebSocket Limitations

- Single worker only (`uvicorn` without `--workers`)
- Reason: In-memory `TranscriptionManager` state
- For multi-worker: migrate task storage to Redis

### RunPod Cold Start

Transcription service handles CUDA initialization failures:
- Detects errors: "model", "initialization", "cuda failed", "failed to load"
- Auto-retries up to 2 times (10s wait between)
- Creates new job if first one fails
- Falls back to lighter model ("small") if persistent GPU errors

### Material File Path Consistency

**CRITICAL**: When saving materials to disk, filename must be sanitized identically in ALL services:
```python
safe_filename = "".join(c for c in filename if c.isalnum() or c in ".-_ ").strip()
file_path = Path("materials") / user_id / f"{material_id}_{safe_filename}"
```
Both `material_service.py` and `telegram_bot_worker/database_sync.py` must use the same sanitization. The `material_id` used in the file path MUST match the DB record ID (pass it explicitly via `create_material(material_id=...)`).

### Nginx DNS Caching After Container Rebuild

When rebuilding containers on production (`docker compose up -d --build`), nginx caches the old container IP. This causes **502 Bad Gateway**. Fix:
```bash
docker exec nginx nginx -s reload
```
Always reload nginx after rebuilding any upstream service (launches-ui, telegram-worker).

## Testing Checklist

When making changes, verify:

1. **Multi-tenancy**: Different users see different data
2. **Authentication**: Protected routes require valid JWT
3. **First user**: Auto-granted `admin` role
4. **WebSocket**: Real-time progress updates work
5. **Docker build**: `docker compose up --build` succeeds
6. **Health checks**: All services show "healthy" status

## Production Deployment

```bash
# 1. Update .env with production values
cp .env.example .env
nano .env  # Fill in secrets

# 2. Build and start
docker compose up -d --build

# 3. IMPORTANT: Reload nginx to pick up new container IPs
docker exec nginx nginx -s reload

# 4. Check logs
docker compose logs -f

# 5. Verify health
curl https://yourdomain.com/health
curl https://yourdomain.com/api/v1/telegram-worker/health

# 6. Register first user (becomes admin)
```

See nginx/nginx.conf for SSL configuration (Let's Encrypt via certbot).

## Debugging Tips

### Database inspection

```bash
docker exec -it postgres psql -U launches_user -d launches_db
\dt                    # List tables
SELECT * FROM users;   # View users
```

### Qdrant inspection

```bash
# List collections
curl http://localhost:6333/collections

# Check collection info
curl http://localhost:6333/collections/books_posts
```

### View logs

```bash
# Real-time backend logs
docker compose logs -f launches-ui

# Last 100 lines
docker compose logs --tail 100 launches-ui

# Multiple services
docker compose logs -f launches-ui postgres
```

### Common errors

- **401 Unauthorized**: JWT expired or invalid (re-login)
- **404 on /api/v1/books/\***: Check router is registered in main.py
- **WebSocket disconnect (code 1008)**: Task not found (server restarted)
- **Health check failing**: Check service dependencies (postgres, qdrant)
- **502 Bad Gateway after deploy**: Nginx cached old container IP → `docker exec nginx nginx -s reload`
- **Telegram bot not sending files**: Check material file path matches DB record (sanitized filename + same material_id)

---

**Last updated**: February 2026
