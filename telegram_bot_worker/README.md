# Telegram Bot Worker

Multi-bot worker service for managing multiple Telegram bots in a single process using aiogram Multibot mode.

## Features

- **Multibot Mode**: Manage 10-50 bots in one process (~300MB memory)
- **Dynamic Management**: Add/remove bots without restart
- **Hot Reload**: Update questions without downtime
- **Auto-Sync**: Automatic synchronization with PostgreSQL (10s interval)
- **Isolation**: Multi-tenancy via middleware (bot-specific context)
- **HTTP API**: Control bots via REST endpoints

## Architecture

```
FastAPI Backend → HTTP API → Telegram Bot Worker
                              ├─ BotManager (in-memory)
                              ├─ aiogram Dispatcher
                              └─ DatabaseSyncService
                              ↓
                          PostgreSQL
```

## Components

### BotManager (`bot_manager.py`)
Core component managing bot instances and their lifecycle.

**Methods**:
- `add_bot()` - Add/update bot
- `remove_bot()` - Remove bot
- `update_bot_config()` - Hot reload questions
- `start_polling()` - Start polling for all bots

### DatabaseSyncService (`database_sync.py`)
Background service syncing bots from PostgreSQL every 10 seconds.

**Logic**:
1. Fetch running bots from DB
2. Compare with current state
3. Add/remove/update bots automatically

### BotContextMiddleware (`middleware/bot_context.py`)
Injects bot-specific context into handlers for isolation.

**Injected data**:
- `bot_id` - Bot identifier
- `questions` - Bot questions
- `admin_user_id` - Owner ID

## API Endpoints

### Control API (`/worker/*`)

```bash
# Add or update bot
POST /worker/bots/{bot_id}
Body: {
  "bot_id": "string",
  "token": "string",
  "questions": [...],
  "admin_user_id": "string"
}

# Remove bot
DELETE /worker/bots/{bot_id}

# List active bots
GET /worker/bots

# Force reload from database
POST /worker/bots/reload

# Health check
GET /worker/health
```

## Environment Variables

Required:
- `POSTGRES_HOST` - PostgreSQL host (default: postgres)
- `POSTGRES_PORT` - PostgreSQL port (default: 5432)
- `POSTGRES_USER` - Database user
- `POSTGRES_PASSWORD` - Database password
- `POSTGRES_DB` - Database name
- `BOT_TOKEN_ENCRYPTION_KEY` - Fernet key for token decryption

Optional:
- `DATABASE_SYNC_INTERVAL` - Sync interval in seconds (default: 10)
- `WORKER_HOST` - Host to bind (default: 0.0.0.0)
- `WORKER_PORT` - Port to bind (default: 8001)

## Local Development

### Setup

```bash
cd telegram_bot_worker

# Install dependencies
pip install -r requirements.txt

# Copy .env from parent
cp ../.env .env

# Run worker
uvicorn main:app --reload --host 0.0.0.0 --port 8001
```

### Testing

```bash
# Run test script
./test_worker.sh

# Or manual tests
curl http://localhost:8001/health
curl http://localhost:8001/worker/bots
```

## Docker

### Build

```bash
docker build -t telegram-worker:latest .
```

### Run

```bash
docker run -d \
  --name telegram-worker \
  -p 8001:8001 \
  -e POSTGRES_HOST=postgres \
  -e POSTGRES_USER=launches_user \
  -e POSTGRES_PASSWORD=your_password \
  -e POSTGRES_DB=launches_db \
  -e BOT_TOKEN_ENCRYPTION_KEY=your_key \
  telegram-worker:latest
```

### Docker Compose

See `docker-compose.yml` in project root:

```bash
# Start worker with all services
docker compose up -d telegram-worker

# View logs
docker compose logs -f telegram-worker

# Restart
docker compose restart telegram-worker
```

## Database Schema

Worker uses existing tables:
- `telegram_bots` - Bot configurations (source of truth)
- `bot_questions` - Survey questions
- `bot_question_options` - Question options
- `bot_responses` - User responses

**Important**: Worker reads `status='running'` and `updated_at` for sync.

## Handler Flow

1. User sends `/start` to bot
2. Telegram updates arrive at Dispatcher
3. BotContextMiddleware injects bot context
4. StartHandler receives: `bot_id`, `questions`, `database`
5. Handler creates/loads session from DB
6. Handler sends first question with inline keyboard
7. User clicks answer → CallbackHandler
8. Handler saves answer, shows next question or completion

## Memory Usage

Approximate memory per bot: ~5-6MB

| Bots | Memory |
|------|--------|
| 10   | ~150MB |
| 25   | ~225MB |
| 50   | ~350MB |

Base overhead: ~100MB (Python + aiogram + asyncpg)

## Monitoring

### Health Check

```bash
curl http://localhost:8001/health
```

Response:
```json
{
  "status": "healthy",
  "active_bots": 5,
  "polling": true
}
```

### List Bots

```bash
curl http://localhost:8001/worker/bots
```

Response:
```json
{
  "bots": [
    {
      "bot_id": "uuid",
      "active": true,
      "questions_count": 5
    }
  ],
  "count": 1
}
```

## Troubleshooting

### Bot not starting

1. Check Worker logs: `docker compose logs -f telegram-worker`
2. Verify token: `SELECT bot_token_encrypted FROM telegram_bots WHERE id='...'`
3. Check database sync: `curl http://localhost:8001/worker/bots/reload`

### Database sync not working

1. Verify sync interval: `echo $DATABASE_SYNC_INTERVAL`
2. Check database connection: Worker logs should show "Starting DatabaseSyncService"
3. Force sync: `POST /worker/bots/reload`

### Memory issues

1. Check active bots: `GET /worker/bots`
2. Monitor with: `docker stats telegram-worker`
3. If >50 bots, consider horizontal scaling (multiple Workers)

## Migration from Docker-per-bot

See project root `MIGRATION.md` for step-by-step migration guide.

Key differences:
- **Before**: 1 bot = 1 Docker container (~50MB each)
- **After**: All bots in 1 Worker process (~5-6MB per bot)
- **Migration time**: ~10 minutes downtime
- **Rollback**: Simple (restart old system)

## Future Improvements

### Webhooks (planned)

Replace polling with webhooks for better performance:

```python
# Add webhook endpoint
@router.post("/webhook/{bot_id}")
async def webhook(bot_id: str, update: dict):
    # Process update
    pass
```

Requires: Public URL with SSL certificate

### Horizontal Scaling (>50 bots)

Shard bots across multiple Workers:

```
Load Balancer → Worker 1 (bots 1-25)
              → Worker 2 (bots 26-50)
              → Worker 3 (bots 51-75)
```

### Metrics (Prometheus)

```python
from prometheus_client import Counter, Gauge

active_bots = Gauge("worker_active_bots", "Active bots")
updates_total = Counter("worker_updates_total", "Total updates")
```

## License

Part of Launches UI project.
