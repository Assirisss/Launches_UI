# Migration Guide: Docker-per-bot → Worker-based Multibot

This guide describes the migration process from "1 bot = 1 Docker container" architecture to unified Worker service.

## Overview

**Before**: Each bot runs in separate Docker container managed via Docker API
**After**: All bots run in single Worker process with aiogram Multibot mode

**Benefits**:
- 🚀 **Scalability**: 50 bots in ~300MB vs 2.5GB
- ⚡ **Speed**: Add bot in 1 sec vs 5-10 sec
- 🔧 **Simplicity**: Single process, centralized logs
- 🎯 **Hot reload**: Update questions without restart

**Downtime**: ~10 minutes (acceptable)

## Prerequisites

Before starting migration:

1. ✅ All Worker components implemented and tested
2. ✅ Docker Compose updated with telegram-worker service
3. ✅ Backend updated to use HTTP API (telegram_bot_service.py)
4. ✅ Low user activity period scheduled

## Phase 1: Preparation (NO downtime)

### Step 1: Build Worker

```bash
cd telegram_bot_worker

# Build Docker image
docker build -t telegram-worker:latest .

# Test locally (optional)
docker run -d --name test-worker \
  -p 8001:8001 \
  -e POSTGRES_HOST=localhost \
  -e POSTGRES_USER=launches_user \
  -e POSTGRES_PASSWORD=your_password \
  -e POSTGRES_DB=launches_db \
  -e BOT_TOKEN_ENCRYPTION_KEY=your_key \
  telegram-worker:latest

# Check health
curl http://localhost:8001/health

# Stop test
docker stop test-worker && docker rm test-worker
```

### Step 2: Start Worker in parallel

```bash
# Add telegram-worker to docker-compose.yml (already done)
# Start Worker alongside existing system
docker compose up -d telegram-worker

# Verify Worker is running
docker compose ps telegram-worker
docker compose logs -f telegram-worker

# Check health
curl http://localhost:8001/health
# Expected: {"status": "healthy", "active_bots": 0, "polling": true}
```

### Step 3: Test Worker with dummy bot (optional)

```bash
# Create test bot in database (use existing bot or create dummy)
# Call Worker API manually
curl -X POST http://localhost:8001/worker/bots/test-bot-123 \
  -H "Content-Type: application/json" \
  -d '{
    "bot_id": "test-bot-123",
    "token": "YOUR_TEST_BOT_TOKEN",
    "questions": [
      {
        "id": "q1",
        "question_text": "Test question?",
        "order": 0,
        "options": [
          {"id": "opt1", "text": "Option 1", "order": 0},
          {"id": "opt2", "text": "Option 2", "order": 1}
        ]
      }
    ],
    "admin_user_id": "test-user"
  }'

# Verify bot was added
curl http://localhost:8001/worker/bots

# Test bot in Telegram: send /start

# Remove test bot
curl -X DELETE http://localhost:8001/worker/bots/test-bot-123
```

## Phase 2: Migration (downtime ~10 minutes)

### IMPORTANT: Choose maintenance window
- Low user activity period
- Notify users about short downtime
- Have rollback plan ready

### Step 1: Stop all existing bot containers

```bash
# List all telegram-bot containers
docker ps | grep telegram-bot

# Stop all telegram-bot containers
docker ps | grep telegram-bot | awk '{print $1}' | xargs -r docker stop

# Verify all stopped
docker ps | grep telegram-bot
# Expected: no output
```

### Step 2: Update database status

```bash
# Set all running bots to stopped (Worker will auto-sync and restart them)
docker exec -it postgres psql -U launches_user -d launches_db -c \
  "UPDATE telegram_bots SET status='stopped', container_id=NULL WHERE status='running';"

# Verify
docker exec -it postgres psql -U launches_user -d launches_db -c \
  "SELECT id, name, status FROM telegram_bots;"
```

### Step 3: Deploy updated backend

```bash
# Backend code already updated (telegram_bot_service.py uses HTTP API)
# Rebuild and restart launches-ui
docker compose up -d --build launches-ui

# Wait for health check
docker compose ps launches-ui
# Should show "healthy" status

# Check logs
docker compose logs -f launches-ui | head -50
# Should see: "Telegram Worker URL: http://telegram-worker:8001"
```

### Step 4: Trigger Worker sync

Worker auto-syncs every 10 seconds, but you can force it:

```bash
# Force reload bots from database
curl -X POST http://localhost:8001/worker/bots/reload

# OR wait 10 seconds for auto-sync
sleep 10

# Check active bots
curl http://localhost:8001/worker/bots
# Expected: list of bots with status='running' from DB
```

### Step 5: Verify bots are running

```bash
# 1. Check Worker
curl http://localhost:8001/worker/bots | jq '.count'
# Expected: number of bots that were running before migration

# 2. Check in Telegram
# Send /start to one of your bots
# Expected: Bot responds with first question

# 3. Check database
docker exec -it postgres psql -U launches_user -d launches_db -c \
  "SELECT id, name, status FROM telegram_bots WHERE status='running';"
# Expected: All bots with status='running'

# 4. Check logs
docker compose logs -f telegram-worker
# Should see: "Bot {id} added successfully" for each bot
```

### Step 6: Verify frontend UI

```bash
# Open frontend in browser
# Go to Telegram Bots section
# Check status shows "running"
# Try Stop/Start bot via UI
# Expected: Works via Worker API
```

## Phase 3: Cleanup (after successful migration)

### Step 1: Remove old bot containers

```bash
# List all stopped telegram-bot containers
docker ps -a | grep telegram-bot

# Remove them
docker ps -a | grep telegram-bot | awk '{print $1}' | xargs -r docker rm

# Verify
docker ps -a | grep telegram-bot
# Expected: no output
```

### Step 2: Remove old images (optional)

```bash
# List telegram-bot images
docker images | grep telegram-bot

# Remove old telegram-bot image (keep only if needed for rollback)
# docker rmi telegram-bot:latest
```

### Step 3: Remove container_id column (optional)

This is optional - column is harmless and can stay for backward compatibility.

```sql
-- Run in postgres
docker exec -it postgres psql -U launches_user -d launches_db

-- Remove column
ALTER TABLE telegram_bots DROP COLUMN IF EXISTS container_id;

-- Verify
\d telegram_bots
```

### Step 4: Update documentation

Already done:
- ✅ CLAUDE.md updated with Worker architecture
- ✅ telegram_bot_worker/README.md created
- ✅ This MIGRATION_GUIDE.md

## Rollback Plan (if something goes wrong)

If migration fails and you need to rollback:

### Step 1: Stop Worker

```bash
docker compose stop telegram-worker
```

### Step 2: Revert backend code

```bash
# If you committed changes:
git revert HEAD

# OR restore from backup:
# cp backup/telegram_bot_service.py backend/app/services/

# Rebuild launches-ui
docker compose up -d --build launches-ui
```

### Step 3: Restore docker-compose.yml

```bash
# Revert docker-compose.yml changes
git checkout docker-compose.yml

# Remove Worker mount and env vars
# Restore Docker socket mount and user: "0:0"

# Restart launches-ui
docker compose restart launches-ui
```

### Step 4: Start bots via old method

```bash
# Use frontend UI to Stop/Start each bot
# Old Docker API code will create containers again
```

**Rollback time**: ~5 minutes

## Verification Checklist

After migration, verify:

- [ ] All bots appear in `curl http://localhost:8001/worker/bots`
- [ ] Bots respond to `/start` in Telegram
- [ ] Frontend shows correct bot status
- [ ] Stop/Start bot via UI works
- [ ] Questions can be updated via UI
- [ ] New bot can be created and started
- [ ] User responses are saved to database
- [ ] Worker auto-syncs on question updates (wait 10s after edit)
- [ ] Worker survives restart: `docker compose restart telegram-worker`
- [ ] Memory usage is reasonable: `docker stats telegram-worker`

## Monitoring Post-Migration

### Daily checks (first week)

```bash
# Check Worker health
curl http://localhost:8001/health

# Check active bots count
curl http://localhost:8001/worker/bots | jq '.count'

# Check memory usage
docker stats telegram-worker --no-stream

# Check logs for errors
docker compose logs --tail=100 telegram-worker | grep -i error
```

### Alert on issues

Set up alerts for:
- Worker container stopped/unhealthy
- Memory usage >500MB (if <50 bots)
- Active bots count drops unexpectedly
- Repeated errors in logs

## Troubleshooting

### Problem: Bot not starting after migration

**Symptoms**: Bot shows in DB but not in Worker

**Solution**:
```bash
# Force sync
curl -X POST http://localhost:8001/worker/bots/reload

# Check Worker logs
docker compose logs -f telegram-worker
```

### Problem: "Worker API error: 500"

**Symptoms**: Backend can't start bot, error in logs

**Solution**:
```bash
# Check Worker is running
docker compose ps telegram-worker

# Check Worker logs
docker compose logs telegram-worker

# Restart Worker
docker compose restart telegram-worker
```

### Problem: Bot responds but answers not saving

**Symptoms**: User completes survey but no data in DB

**Solution**:
```bash
# Check database connection in Worker
docker compose logs telegram-worker | grep -i "database\|postgres"

# Verify bot_responses table
docker exec -it postgres psql -U launches_user -d launches_db -c \
  "SELECT * FROM bot_responses ORDER BY created_at DESC LIMIT 5;"
```

### Problem: High memory usage

**Symptoms**: Worker using >1GB memory

**Solution**:
```bash
# Check active bots count
curl http://localhost:8001/worker/bots | jq '.count'

# If >50 bots, consider horizontal scaling
# Check for memory leaks: restart Worker and monitor
docker compose restart telegram-worker
watch -n 5 'docker stats telegram-worker --no-stream'
```

## Success Metrics

Migration is successful if:

1. ✅ All bots running in single Worker process
2. ✅ No Docker containers for individual bots
3. ✅ Memory usage: ~5-6MB per bot + 100MB overhead
4. ✅ Bot start time: <2 seconds (vs 5-10 sec before)
5. ✅ Zero user-reported issues
6. ✅ Database sync working (10s interval)
7. ✅ Hot reload working (questions update without restart)

## Next Steps

After successful migration:

1. **Monitor**: Watch metrics for 1 week
2. **Optimize**: Tune sync interval if needed
3. **Scale**: Add more bots if needed
4. **Webhooks**: Plan migration from polling to webhooks (requires public URL + SSL)
5. **Metrics**: Add Prometheus metrics for better monitoring

## Support

If you encounter issues:

1. Check logs: `docker compose logs -f telegram-worker`
2. Review this guide's Troubleshooting section
3. Test Worker API manually: `./telegram_bot_worker/test_worker.sh`
4. Rollback if critical issues (see Rollback Plan)

---

**Migration completed by**: [Your Name]
**Migration date**: [Date]
**Downtime duration**: [X minutes]
**Bots migrated**: [N bots]
**Issues encountered**: [None / List issues]
