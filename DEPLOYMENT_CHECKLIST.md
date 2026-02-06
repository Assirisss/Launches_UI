# ✅ Быстрый чеклист деплоя

## Перед деплоем

```bash
# 1. Проверьте версии
docker --version          # >= 24.0
docker compose version    # >= 2.20

# 2. Склонируйте код
cd /opt
git clone <repo-url> Launches_UI
cd Launches_UI

# 3. Создайте .env
cp .env.example .env

# 4. Сгенерируйте секреты
openssl rand -hex 32  # → JWT_SECRET
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # → BOT_TOKEN_ENCRYPTION_KEY

# 5. Отредактируйте .env
nano .env
```

## Обязательные переменные в .env

```bash
POSTGRES_PASSWORD=YOUR_STRONG_PASSWORD
JWT_SECRET=<openssl-rand-hex-32>
BOT_TOKEN_ENCRYPTION_KEY=<fernet-key>
TELEGRAM_API_ID=<from-my.telegram.org>
TELEGRAM_API_HASH=<from-my.telegram.org>
CORS_ORIGINS=https://yourdomain.com
```

## Запуск

```bash
# 1. Билд
docker compose build

# 2. Запуск
docker compose up -d

# 3. Проверка (подождите 30-60 сек)
docker compose ps

# Все контейнеры должны быть "Up (healthy)":
# ✓ postgres          Up (healthy)
# ✓ qdrant            Up (healthy)
# ✓ lightrag          Up
# ✓ telegram-worker   Up (healthy)  ← НОВЫЙ
# ✓ launches-ui       Up (healthy)
# ✓ nginx             Up
# ✓ certbot           Up
```

## Проверка работоспособности

```bash
# 1. Worker health
docker exec launches-ui curl http://telegram-worker:8001/worker/health
# Ожидаем: {"status":"healthy","active_bots":0,...}

# 2. Backend health
curl http://localhost:8000/health

# 3. Логи worker
docker compose logs telegram-worker | tail -20

# 4. Проверьте БД
docker exec postgres psql -U launches_user -d launches_db -c "\dt" | grep telegram_bots
```

## Создание первого бота

1. Откройте `http://your-server-ip`
2. Зарегистрируйтесь (первый = admin)
3. Получите bot token у [@BotFather](https://t.me/BotFather)
4. Создайте бота в UI: **Боты** → **Создать**
5. Запустите: **Боты** → **Запустить**
6. Проверьте логи:

```bash
docker compose logs -f telegram-worker
# Ожидаем: "Starting polling for 1 bot(s)", "Polling started"
```

7. Тест в Telegram: отправьте `/start` вашему боту

## Что проверить если не работает

### Worker не стартует

```bash
docker compose logs telegram-worker
# Частые причины:
# - Нет BOT_TOKEN_ENCRYPTION_KEY в .env
# - PostgreSQL не готов (увеличьте start_period)
# - Неверный POSTGRES_PASSWORD
```

### Backend не видит worker

```bash
docker exec launches-ui curl -v http://telegram-worker:8001/worker/health
# Если "Could not resolve host" → проблема с Docker сетью
docker compose restart
```

### Бот не отвечает

```bash
# 1. Проверьте статус
docker exec launches-ui curl http://telegram-worker:8001/worker/bots
# Должен быть: "polling": true

# 2. Проверьте логи
docker compose logs telegram-worker | grep -i error

# 3. Проверьте токен бота (валидность)
curl https://api.telegram.org/bot<YOUR_TOKEN>/getMe
```

## Обновление

```bash
docker compose down
git pull
docker compose build telegram-worker launches-ui
docker compose up -d
docker compose ps  # Все "healthy"
```

## Backup

```bash
# БД
docker exec postgres pg_dump -U launches_user -d launches_db > backup_$(date +%Y%m%d).sql

# ВАЖНО: Храните BOT_TOKEN_ENCRYPTION_KEY из .env!
# Без него восстановленные токены ботов будут нечитаемы
```

## Мониторинг

```bash
# Real-time логи
docker compose logs -f telegram-worker

# Ресурсы
docker stats telegram-worker
# Норма: 100-150MB (без ботов), 250-350MB (5-10 ботов)

# Количество ботов
docker exec launches-ui curl http://telegram-worker:8001/worker/bots | jq '.count'
```

## Быстрые команды

```bash
# Перезапуск worker
docker compose restart telegram-worker

# Просмотр логов последних 5 минут
docker compose logs --since 5m telegram-worker

# Очистка старых образов
docker system prune -a

# Подключение к БД
docker exec -it postgres psql -U launches_user -d launches_db
```

## Контакты для помощи

При проблемах соберите диагностику:

```bash
docker compose ps > status.txt
docker compose logs --tail=100 telegram-worker > worker_logs.txt
docker compose logs --tail=100 launches-ui > backend_logs.txt
docker exec launches-ui curl http://telegram-worker:8001/worker/health > health.txt
```

Отправьте файлы в GitHub Issues: https://github.com/your-repo/issues

---

**Полная документация**: `DEPLOYMENT_GUIDE.md`
