# Telegram Bot Worker Architecture

## High-Level Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         User Devices                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │Telegram  │  │Telegram  │  │Telegram  │  │  ...     │        │
│  │Client 1  │  │Client 2  │  │Client 3  │  │          │        │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘        │
└───────┼─────────────┼─────────────┼─────────────┼───────────────┘
        │             │             │             │
        │             │             │             │
        └─────────────┴─────────────┴─────────────┘
                      │
            ┌─────────▼──────────┐
            │  Telegram Bot API  │
            └─────────┬──────────┘
                      │
        ┌─────────────┴─────────────┐
        │                           │
┌───────▼────────┐         ┌────────▼────────┐
│   Bot Token 1  │   ...   │   Bot Token N   │
└───────┬────────┘         └────────┬────────┘
        │                           │
        └──────────┬────────────────┘
                   │ (Polling)
        ┌──────────▼──────────────────────────────────────┐
        │      Telegram Bot Worker (Single Process)       │
        │  ┌────────────────────────────────────────────┐ │
        │  │         aiogram Dispatcher                 │ │
        │  │         (Multibot Mode)                    │ │
        │  └──────────┬─────────────────────────────────┘ │
        │             │                                    │
        │  ┌──────────▼─────────────────────────────────┐ │
        │  │      BotContextMiddleware                  │ │
        │  │  (Inject: bot_id, questions, admin_user)  │ │
        │  └──────────┬─────────────────────────────────┘ │
        │             │                                    │
        │  ┌──────────▼─────────────────────────────────┐ │
        │  │              Handlers                      │ │
        │  │  ┌────────────┐  ┌──────────────────────┐ │ │
        │  │  │   /start   │  │  Callback Handler    │ │ │
        │  │  │  Handler   │  │  (answer:X:Y)        │ │ │
        │  │  └────────────┘  └──────────────────────┘ │ │
        │  └────────────────────────────────────────────┘ │
        │                                                  │
        │  ┌────────────────────────────────────────────┐ │
        │  │           BotManager                       │ │
        │  │  ┌──────┐  ┌──────┐       ┌──────┐        │ │
        │  │  │Bot 1 │  │Bot 2 │  ...  │Bot N │        │ │
        │  │  └──────┘  └──────┘       └──────┘        │ │
        │  │  (In-memory state + configs)              │ │
        │  └───────┬────────────────────────────────────┘ │
        │          │                                       │
        │  ┌───────▼────────────────────────────────────┐ │
        │  │      DatabaseSyncService                   │ │
        │  │   (Auto-sync every 10 seconds)             │ │
        │  └───────┬────────────────────────────────────┘ │
        │          │                                       │
        │  ┌───────▼────────────────────────────────────┐ │
        │  │          Database Client                   │ │
        │  │  (asyncpg connection pool)                 │ │
        │  └───────┬────────────────────────────────────┘ │
        │          │                                       │
        │  ┌───────▼────────────────────────────────────┐ │
        │  │        Worker Control API                  │ │
        │  │  POST   /worker/bots/{bot_id}              │ │
        │  │  DELETE /worker/bots/{bot_id}              │ │
        │  │  GET    /worker/bots                       │ │
        │  │  POST   /worker/bots/reload                │ │
        │  │  GET    /worker/health                     │ │
        │  └───────▲────────────────────────────────────┘ │
        └──────────┼────────────────────────────────────────┘
                   │ (HTTP API)
        ┌──────────┴────────────────────────────────────┐
        │      FastAPI Backend (launches-ui)            │
        │  ┌────────────────────────────────────────┐   │
        │  │    telegram_bot_service.py             │   │
        │  │  - start_bot_container() → HTTP POST   │   │
        │  │  - stop_bot_container() → HTTP DELETE  │   │
        │  │  - get_bot_status() → HTTP GET         │   │
        │  └────────────────────────────────────────┘   │
        └──────────┬────────────────────────────────────┘
                   │
        ┌──────────▼────────────────────────────────────┐
        │           PostgreSQL Database                 │
        │  ┌────────────────────────────────────────┐   │
        │  │  telegram_bots (source of truth)       │   │
        │  │  - id, name, token, status, updated_at │   │
        │  ├────────────────────────────────────────┤   │
        │  │  bot_questions                         │   │
        │  │  - id, bot_id, question_text, order    │   │
        │  ├────────────────────────────────────────┤   │
        │  │  bot_question_options                  │   │
        │  │  - id, question_id, option_text        │   │
        │  ├────────────────────────────────────────┤   │
        │  │  bot_responses                         │   │
        │  │  - bot_id, telegram_user_id, responses │   │
        │  └────────────────────────────────────────┘   │
        └───────────────────────────────────────────────┘
```

## Component Interactions

### 1. Bot Lifecycle

```
┌──────────────────────────────────────────────────────────────┐
│                    Add Bot Flow                              │
└──────────────────────────────────────────────────────────────┘

Frontend UI
    │
    │ POST /api/v1/telegram-bot/start
    ▼
FastAPI Backend (telegram_bot_service.py)
    │
    │ 1. Load bot config from DB
    │ 2. Decrypt token
    │ 3. Load questions
    │
    │ POST /worker/bots/{bot_id}
    │ Body: {bot_id, token, questions, admin_user_id}
    ▼
Worker Control API (api/control.py)
    │
    │ await bot_manager.add_bot(...)
    ▼
BotManager (bot_manager.py)
    │
    │ 1. Create Bot instance (aiogram)
    │ 2. Create Router
    │ 3. Register handlers
    │ 4. Store in self.bots[bot_id]
    │ 5. Include router in Dispatcher
    │
    ▼
Bot added to polling loop ✓
```

### 2. Message Handling Flow

```
┌──────────────────────────────────────────────────────────────┐
│                  User sends /start                           │
└──────────────────────────────────────────────────────────────┘

Telegram User
    │
    │ /start
    ▼
Telegram Bot API
    │
    │ Update (polling)
    ▼
aiogram Dispatcher
    │
    │ Route to handler
    ▼
BotContextMiddleware
    │
    │ 1. Get Bot instance from data
    │ 2. Find bot_id in BotManager
    │ 3. Inject: bot_id, questions, admin_user_id
    │
    ▼
StartHandler (handlers/start_handler.py)
    │
    │ 1. Get/create session in DB
    │ 2. Check if completed
    │ 3. Send first question with inline keyboard
    │
    ▼
Response sent to user ✓
```

### 3. Database Sync Flow

```
┌──────────────────────────────────────────────────────────────┐
│              Auto-Sync (Every 10 seconds)                    │
└──────────────────────────────────────────────────────────────┘

Timer (10s)
    │
    ▼
DatabaseSyncService (database_sync.py)
    │
    │ 1. Fetch running bots from PostgreSQL
    │    SELECT * FROM telegram_bots WHERE status='running'
    │
    │ 2. Compare with current state
    │    - New bots: db_bot_ids - current_bot_ids
    │    - Removed bots: current_bot_ids - db_bot_ids
    │    - Updated bots: changed updated_at
    │
    │ 3. Add new bots
    ▼
BotManager.add_bot() for each new bot
    │
    │ 4. Remove deleted bots
    ▼
BotManager.remove_bot() for each removed bot
    │
    │ 5. Update changed bots
    ▼
BotManager.update_bot_config() for each updated bot
    │
    ▼
Sync complete ✓
```

### 4. Answer Processing Flow

```
┌──────────────────────────────────────────────────────────────┐
│            User clicks answer button                         │
└──────────────────────────────────────────────────────────────┘

Telegram User
    │
    │ Click: "Option A"
    │ Callback data: "answer:0:Option A"
    ▼
Telegram Bot API
    │
    │ CallbackQuery
    ▼
aiogram Dispatcher
    │
    │ Route to callback handler
    ▼
BotContextMiddleware
    │
    │ Inject: bot_id, questions, database
    │
    ▼
CallbackHandler (handlers/callback_handler.py)
    │
    │ 1. Parse callback data
    │    - question_index = 0
    │    - answer_text = "Option A"
    │
    │ 2. Save to database
    │    database.save_answer(bot_id, user_id, "question_0", "Option A")
    │
    │ 3. Check if more questions
    │    - If yes: Edit message with next question
    │    - If no: Complete session, send thank you
    │
    ▼
Response sent ✓
```

## Data Flow

### Bot Configuration

```
PostgreSQL telegram_bots table (source of truth)
    │
    │ (every 10s)
    ▼
DatabaseSyncService
    │
    │ sync
    ▼
BotManager.bot_configs (in-memory)
    │
    │ middleware
    ▼
Handler context (per request)
```

### User Session

```
Telegram User → /start
    │
    ▼
database.get_or_create_session()
    │
    ▼
PostgreSQL bot_responses table
    │
    │ session_id, bot_id, telegram_user_id, responses{}
    │
    ▼
Handler uses session data
    │
    │ answer received
    ▼
database.save_answer()
    │
    │ UPDATE responses SET responses = json_set(...)
    │
    ▼
PostgreSQL bot_responses updated
    │
    │ all questions answered
    ▼
database.complete_session()
    │
    │ UPDATE responses SET completed_at = NOW()
    │
    ▼
Session complete ✓
```

## Threading & Concurrency

### Main Event Loop

```
main.py
    │
    │ lifespan startup
    ├─► BotManager initialized
    ├─► DatabaseSyncService.start()
    │   └─► Background task (sync loop)
    │
    ├─► BotManager.start_polling()
    │   └─► Background task (polling loop)
    │
    └─► FastAPI app running (HTTP server)

Single asyncio event loop:
    │
    ├─► Polling task (Dispatcher)
    ├─► Sync task (DatabaseSyncService)
    ├─► HTTP requests (FastAPI)
    └─► Database operations (asyncpg pool)
```

### Concurrency Safety

- **BotManager**: Protected by `asyncio.Lock` for add/remove/update
- **Database**: Connection pool (2-10 connections)
- **Handlers**: Isolated by `bot_id` via middleware
- **No shared state** between handlers (except via DB)

## Memory Layout

```
Telegram Bot Worker Process (~350MB for 50 bots)
    │
    ├─► Python Runtime (~50MB)
    │
    ├─► aiogram + asyncpg (~50MB)
    │
    ├─► BotManager
    │   ├─► Bot instances (50 bots × 5MB) = 250MB
    │   │   └─► Each Bot: session, token, handlers
    │   │
    │   ├─► bot_configs (50 bots × 10KB) = 500KB
    │   │   └─► Each config: questions, admin_user_id
    │   │
    │   └─► bot_routers (50 bots × 5KB) = 250KB
    │       └─► Each router: handler registrations
    │
    └─► Database pool (~5MB)
        └─► 2-10 connections
```

## Scaling Considerations

### Vertical Scaling (Single Worker)

- **Limit**: ~50 bots per Worker
- **Memory**: ~350MB for 50 bots
- **CPU**: 1-2 cores sufficient
- **Network**: Polling ~1-2 req/sec per bot

### Horizontal Scaling (Multiple Workers)

```
┌────────────────────────────────────────────────┐
│            Load Balancer / Sharding            │
└───┬─────────────┬─────────────┬────────────────┘
    │             │             │
┌───▼────┐   ┌────▼────┐   ┌────▼────┐
│Worker 1│   │Worker 2│   │Worker 3│
│Bots 1-25│  │Bots 26-50│ │Bots 51-75│
└────┬───┘   └─────┬───┘   └─────┬───┘
     │             │             │
     └─────────────┴─────────────┘
                   │
           ┌───────▼────────┐
           │   PostgreSQL   │
           └────────────────┘
```

**Sharding Strategy**:
- By `admin_user_id` hash
- Or by `bot_id` hash
- Requires: Service discovery, health checks

## Security

### Token Security

```
PostgreSQL telegram_bots table
    │
    │ bot_token_encrypted (Fernet encrypted)
    ▼
Database.get_running_bots()
    │
    │ decrypt with BOT_TOKEN_ENCRYPTION_KEY
    ▼
BotManager (memory, temporary)
    │
    │ used for Bot initialization
    ▼
aiogram Bot instance (memory)
    │
    │ used for API calls to Telegram
    ▼
Never logged or exposed via API
```

### Multi-Tenancy Isolation

```
Request arrives
    │
    ▼
BotContextMiddleware
    │
    │ 1. Get Bot instance
    │ 2. Look up bot_id in BotManager
    │ 3. Get bot_config for this bot_id
    │ 4. Inject bot_id into handler data
    │
    ▼
Handler only sees its own bot_id
    │
    │ database.save_answer(bot_id, ...)
    ▼
Database filtered by bot_id
    │
    │ WHERE bot_id = $1
    ▼
No cross-bot data access ✓
```

## Error Handling

### Bot Initialization Failure

```
BotManager.add_bot()
    │
    │ try:
    │     Bot(token=invalid_token)
    │ except:
    │     logger.error("Failed to add bot")
    │     return (don't crash)
    │
    ▼
Other bots continue running ✓
```

### Database Connection Loss

```
DatabaseSyncService._sync_loop()
    │
    │ try:
    │     await database.get_running_bots()
    │ except asyncpg.PostgresError:
    │     logger.error("DB connection failed")
    │     await asyncio.sleep(10)
    │     continue (retry next cycle)
    │
    ▼
Bots keep running with last known config ✓
```

### Handler Exception

```
Handler raises exception
    │
    ▼
aiogram error handler
    │
    │ logger.error(exc_info=True)
    │ return (don't crash dispatcher)
    │
    ▼
Other updates continue processing ✓
```

## Monitoring Points

### Health Check Endpoint

```
GET /worker/health
    │
    ▼
{
  "status": "healthy",
  "active_bots": 10,
  "polling": true
}
```

### Metrics to Monitor

1. **Active bots count**: `GET /worker/bots` → `count`
2. **Memory usage**: `docker stats telegram-worker`
3. **Database connections**: Check asyncpg pool size
4. **Error rate**: Parse logs for ERROR/WARNING
5. **Sync delays**: Check DatabaseSyncService logs
6. **Response time**: Measure API latency

### Log Levels

- **INFO**: Bot add/remove/update, sync events
- **WARNING**: Recoverable errors, retries
- **ERROR**: Failed operations, exceptions
- **DEBUG**: Detailed flow (development only)

---

**Summary**: Worker architecture provides isolation, scalability, and maintainability through clear component separation and asynchronous design.
