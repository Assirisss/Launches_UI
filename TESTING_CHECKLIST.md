# Testing Checklist - Telegram Bot Worker

Quick checklist for testing the new Worker-based architecture.

## Pre-Testing Setup

- [ ] PostgreSQL is running
- [ ] Environment variables are set (see `.env.example`)
- [ ] `BOT_TOKEN_ENCRYPTION_KEY` is configured
- [ ] At least one bot configured in database

## Phase 1: Local Testing (Without Docker)

### 1.1 Install Dependencies

```bash
cd telegram_bot_worker
pip install -r requirements.txt
```

- [ ] All dependencies installed without errors

### 1.2 Start Worker Locally

```bash
# Set environment variables
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_USER=launches_user
export POSTGRES_PASSWORD=your_password
export POSTGRES_DB=launches_db
export BOT_TOKEN_ENCRYPTION_KEY=your_key

# Start worker
uvicorn main:app --reload --host 0.0.0.0 --port 8001
```

Expected output:
```
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Starting Telegram Bot Worker
INFO:     Creating database connection pool
INFO:     Starting DatabaseSyncService (interval: 10s)
INFO:     Polling started
INFO:     Worker started successfully. Active bots: X, Polling: True
INFO:     Application startup complete.
```

- [ ] Worker starts without errors
- [ ] Sees "Worker started successfully"
- [ ] No database connection errors

### 1.3 Test Health Check

```bash
curl http://localhost:8001/health
```

Expected response:
```json
{
  "status": "healthy",
  "active_bots": 0,
  "polling": true
}
```

- [ ] Health endpoint returns 200 OK
- [ ] `status` is "healthy"
- [ ] `polling` is true

### 1.4 Test List Bots

```bash
curl http://localhost:8001/worker/bots
```

Expected response:
```json
{
  "bots": [],
  "count": 0
}
```

- [ ] Bots endpoint returns 200 OK
- [ ] Returns empty list (if no bots in DB with status='running')

### 1.5 Test Root Endpoint

```bash
curl http://localhost:8001/
```

Expected response:
```json
{
  "service": "Telegram Bot Worker",
  "status": "running",
  "active_bots": 0
}
```

- [ ] Root endpoint returns 200 OK

### 1.6 Run Test Script

```bash
./test_worker.sh
```

- [ ] All tests pass
- [ ] No errors in output

## Phase 2: Docker Testing

### 2.1 Build Worker Image

```bash
docker compose build telegram-worker
```

- [ ] Build completes without errors
- [ ] No dependency errors

### 2.2 Start Worker Container

```bash
docker compose up -d telegram-worker
```

- [ ] Container starts
- [ ] Shows as "healthy" after ~5 seconds

### 2.3 Check Container Status

```bash
docker compose ps telegram-worker
```

Expected:
```
NAME              STATUS              PORTS
telegram-worker   Up X seconds (healthy)   8001/tcp
```

- [ ] Container is running
- [ ] Health check passes

### 2.4 Check Logs

```bash
docker compose logs telegram-worker
```

Expected output includes:
- "Starting Telegram Bot Worker"
- "Worker started successfully"
- "Starting polling for all bots"

- [ ] No errors in logs
- [ ] Sees startup messages

### 2.5 Test Health Check (Docker)

```bash
curl http://localhost:8001/health
```

- [ ] Returns healthy status

### 2.6 Check Memory Usage

```bash
docker stats telegram-worker --no-stream
```

Expected: ~100-150MB (without bots) or ~150-400MB (with bots)

- [ ] Memory usage is reasonable

## Phase 3: Integration Testing

### 3.1 Update Backend

```bash
docker compose up -d --build launches-ui
```

- [ ] Backend rebuilds successfully
- [ ] No errors in logs

### 3.2 Check Backend Logs

```bash
docker compose logs launches-ui | grep -i "telegram"
```

Should see:
- "Telegram Worker URL: http://telegram-worker:8001"

- [ ] Backend recognizes Worker URL

### 3.3 Create Test Bot via UI

1. Open frontend in browser
2. Navigate to Telegram Bots section
3. Create new bot (or use existing)
4. Add questions
5. Click "Start Bot"

- [ ] Bot creation works
- [ ] Questions saved
- [ ] Start button works

### 3.4 Verify Bot in Worker

```bash
curl http://localhost:8001/worker/bots
```

Expected: Bot appears in list

- [ ] Bot appears in Worker
- [ ] `active: true`
- [ ] `questions_count` matches

### 3.5 Check Database

```bash
docker exec -it postgres psql -U launches_user -d launches_db -c \
  "SELECT id, name, status FROM telegram_bots WHERE status='running';"
```

- [ ] Bot has status='running'

### 3.6 Test Bot in Telegram

1. Open Telegram
2. Find bot by username
3. Send `/start`

Expected:
- Bot responds with first question
- Inline keyboard with options

- [ ] Bot responds to /start
- [ ] First question appears
- [ ] Inline buttons work

### 3.7 Complete Survey

1. Click answer buttons
2. Progress through all questions
3. Complete survey

Expected:
- Each answer saves
- Next question appears
- Final message: "Спасибо за участие! ✅"

- [ ] All questions appear
- [ ] Answers save (check DB)
- [ ] Completion message shows

### 3.8 Verify Answers in Database

```bash
docker exec -it postgres psql -U launches_user -d launches_db -c \
  "SELECT telegram_user_id, responses, completed_at FROM bot_responses ORDER BY created_at DESC LIMIT 1;"
```

- [ ] Responses saved as JSON
- [ ] `completed_at` is set

## Phase 4: Advanced Testing

### 4.1 Test Stop Bot

Via UI: Click "Stop Bot"

Expected:
- Bot status changes to "stopped"
- Bot removed from Worker

Verify:
```bash
curl http://localhost:8001/worker/bots
```

- [ ] Stop works via UI
- [ ] Bot removed from Worker
- [ ] Database status='stopped'

### 4.2 Test Start Bot Again

Via UI: Click "Start Bot"

Expected:
- Bot starts
- Appears in Worker
- Responds in Telegram

- [ ] Restart works
- [ ] Bot active in Worker
- [ ] Bot responds in Telegram

### 4.3 Test Question Update (Hot Reload)

1. Edit bot questions via UI
2. Save changes
3. Wait 10 seconds (DatabaseSyncService sync)
4. Send `/start` to bot in Telegram

Expected:
- New questions appear WITHOUT restarting Worker

- [ ] Questions updated in UI
- [ ] Worker syncs (check logs: "Updating X bots")
- [ ] New questions in Telegram
- [ ] No Worker restart needed

### 4.4 Test Multiple Bots

If you have multiple bots:

1. Start 2-3 bots
2. Verify all appear in Worker
3. Test each bot in Telegram
4. Verify isolation (each bot has own questions)

- [ ] Multiple bots work
- [ ] All bots respond
- [ ] No data mixing

### 4.5 Test Worker Restart

```bash
docker compose restart telegram-worker
```

Wait 10-15 seconds for startup

Expected:
- Worker restarts
- Bots auto-reload from database
- All bots respond again

Verify:
```bash
curl http://localhost:8001/worker/bots
```

- [ ] Worker restarts successfully
- [ ] Bots reload automatically
- [ ] All bots still work

### 4.6 Test Force Reload

```bash
curl -X POST http://localhost:8001/worker/bots/reload
```

Expected response:
```json
{
  "status": "success",
  "message": "Bots reloaded from database",
  "stats": {
    "before": X,
    "after": Y,
    "active_bots": Z
  }
}
```

- [ ] Force reload works
- [ ] Stats returned
- [ ] Bots still functional

## Phase 5: Error Handling

### 5.1 Test Invalid Bot Token

1. Create bot with invalid token
2. Try to start via UI

Expected:
- Error message from Worker
- Bot status='error'
- Other bots unaffected

- [ ] Invalid token handled gracefully
- [ ] Error shown to user
- [ ] Other bots continue working

### 5.2 Test Database Connection Loss

1. Stop PostgreSQL: `docker compose stop postgres`
2. Check Worker logs
3. Restart PostgreSQL: `docker compose start postgres`
4. Wait 10 seconds

Expected:
- Worker logs show DB connection errors
- Worker continues running with last known state
- After DB restart, sync resumes

- [ ] Worker handles DB loss gracefully
- [ ] Recovers after DB restart
- [ ] No crash

### 5.3 Test Worker Unavailable

1. Stop Worker: `docker compose stop telegram-worker`
2. Try to start bot via UI

Expected:
- Error message: "Failed to connect to Worker"
- Bot status updated in DB

- [ ] Backend handles Worker unavailability
- [ ] User sees clear error message

## Phase 6: Performance Testing

### 6.1 Memory Usage (Light Load)

With 1-5 bots:

```bash
docker stats telegram-worker --no-stream
```

Expected: ~150-200MB

- [ ] Memory usage is low

### 6.2 Memory Usage (Heavy Load)

With 10+ bots:

```bash
docker stats telegram-worker --no-stream
```

Expected: ~200-400MB

- [ ] Memory scales reasonably (~5-6MB per bot)

### 6.3 Response Time

Send `/start` to bot in Telegram, measure time to response.

Expected: <1 second

- [ ] Response time is fast

### 6.4 Database Connections

```bash
docker exec -it postgres psql -U launches_user -d launches_db -c \
  "SELECT count(*) FROM pg_stat_activity WHERE datname='launches_db';"
```

Expected: 2-10 connections (asyncpg pool)

- [ ] Connection count is reasonable

## Pass/Fail Criteria

### ✅ PASS if:

- All Phase 1-3 tests pass
- At least 80% of Phase 4-6 tests pass
- No critical errors in logs
- Memory usage < 500MB for <50 bots
- All bots respond in Telegram
- No data loss

### ❌ FAIL if:

- Worker doesn't start
- Bots don't respond
- Data not saved to database
- Memory usage excessive
- Frequent crashes
- Data mixing between bots

## Troubleshooting

If tests fail, check:

1. **Logs**: `docker compose logs -f telegram-worker`
2. **Environment**: `docker compose config` (verify env vars)
3. **Database**: `docker compose ps postgres` (must be healthy)
4. **Network**: `docker network ls` (launches-network exists)
5. **Ports**: `netstat -an | grep 8001` (not conflicting)

## Rollback

If critical issues found:

```bash
# Stop Worker
docker compose stop telegram-worker

# Revert backend
git checkout backend/app/services/telegram_bot_service.py
git checkout docker-compose.yml

# Restart backend
docker compose up -d --build launches-ui
```

See `MIGRATION_GUIDE.md` for detailed rollback plan.

---

## Testing Sign-off

- **Tested by**: _______________
- **Date**: _______________
- **Phase 1 Result**: ☐ Pass ☐ Fail
- **Phase 2 Result**: ☐ Pass ☐ Fail
- **Phase 3 Result**: ☐ Pass ☐ Fail
- **Phase 4 Result**: ☐ Pass ☐ Fail
- **Phase 5 Result**: ☐ Pass ☐ Fail
- **Phase 6 Result**: ☐ Pass ☐ Fail
- **Overall**: ☐ APPROVED FOR PRODUCTION ☐ NEEDS FIXES

**Notes**:
