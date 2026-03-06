# 🚀 Руководство по деплою Telegram Bot Worker

## 📋 Что мы реализовали

### Архитектура
```
┌─────────────────────────────────────────────────────────┐
│  Launches UI Backend (FastAPI)                          │
│  - telegram_bot_service.py → HTTP client                │
│  - Управление ботами через Worker API                   │
└─────────────────┬───────────────────────────────────────┘
                  │ HTTP: http://telegram-worker:8001
                  │
┌─────────────────▼───────────────────────────────────────┐
│  Telegram Bot Worker (Новый сервис)                     │
│  ┌────────────────────────────────────────────────┐     │
│  │  BotManager (bot_manager.py)                   │     │
│  │  - Динамическое управление ботами             │     │
│  │  - Автоматический restart polling при add/remove│   │
│  │  - Multibot mode (aiogram 3)                   │     │
│  └────────────────────────────────────────────────┘     │
│  ┌────────────────────────────────────────────────┐     │
│  │  DatabaseSyncService (database_sync.py)        │     │
│  │  - Автосинхронизация с DB каждые 10 сек       │     │
│  │  - Обнаружение новых/удаленных ботов           │     │
│  └────────────────────────────────────────────────┘     │
│  ┌────────────────────────────────────────────────┐     │
│  │  Worker Control API (api/control.py)           │     │
│  │  POST   /worker/bots/{bot_id}                  │     │
│  │  DELETE /worker/bots/{bot_id}                  │     │
│  │  GET    /worker/bots                           │     │
│  │  GET    /worker/health                         │     │
│  └────────────────────────────────────────────────┘     │
└─────────────────┬───────────────────────────────────────┘
                  │
┌─────────────────▼───────────────────────────────────────┐
│  PostgreSQL                                             │
│  - telegram_bots (source of truth)                      │
│  - bot_questions, bot_question_options                  │
│  - bot_responses                                        │
└─────────────────────────────────────────────────────────┘
```

### Реализованные компоненты

#### 1. **Telegram Bot Worker** (telegram_bot_worker/)
- ✅ `main.py` - FastAPI приложение с lifespan управлением
- ✅ `bot_manager.py` - Динамическое управление ботами
- ✅ `database_sync.py` - Автосинхронизация с PostgreSQL
- ✅ `database.py` - Database client с asyncpg
- ✅ `config.py` - Конфигурация через pydantic-settings
- ✅ `models.py` - Pydantic модели для API
- ✅ `handlers/start_handler.py` - Обработчик /start
- ✅ `handlers/callback_handler.py` - Обработчик ответов
- ✅ `middleware/bot_context.py` - Инжекция bot_id и questions
- ✅ `api/control.py` - REST API для управления ботами
- ✅ `keyboards/inline_keyboards.py` - Inline клавиатуры
- ✅ `Dockerfile` - Контейнеризация
- ✅ `requirements.txt` - Зависимости

#### 2. **Backend интеграция**
- ✅ `telegram_bot_service.py` - HTTP клиент для Worker API
- ✅ `telegram_bot.py` router - API endpoints для frontend
- ✅ `bot_question_service.py` - Управление вопросами
- ✅ `bot_response_service.py` - Сбор и экспорт ответов

#### 3. **Docker инфраструктура**
- ✅ `docker-compose.yml` - Добавлен сервис `telegram-worker`
- ✅ Healthcheck для worker: `curl -f http://localhost:8001/worker/health`
- ✅ Зависимости: `postgres` → `telegram-worker` → `launches-ui`
- ✅ Внутренняя сеть: только launches-ui имеет доступ к worker

#### 4. **База данных**
- ✅ Таблицы автосоздаются при старте backend:
  - `telegram_bots` - конфигурация ботов
  - `bot_questions` - вопросы
  - `bot_question_options` - варианты ответов
  - `bot_responses` - ответы пользователей

---

## 🔧 Предварительные требования на сервере

### 1. Установленное ПО
```bash
# Проверьте версии
docker --version          # >= 24.0
docker compose version    # >= 2.20
```

### 2. Открытые порты
- **80** - HTTP (nginx)
- **443** - HTTPS (nginx)
- Все остальные порты внутри Docker сети (не нужны публично)

### 3. Системные требования
- **RAM**: минимум 2GB (рекомендуется 4GB)
- **CPU**: 2 cores
- **Disk**: 10GB свободного места

---

## 📦 Шаг 1: Подготовка файлов на сервере

### 1.1 Клонирование репозитория

```bash
# SSH в сервер
ssh your-server

# Клонируйте репозиторий
cd /opt  # или другая директория
git clone <your-repo-url> Launches_UI
cd Launches_UI
```

### 1.2 Создание .env файла

```bash
# Скопируйте пример
cp .env.example .env

# Отредактируйте .env
nano .env
```

**КРИТИЧЕСКИ ВАЖНЫЕ переменные для Telegram Bot Worker:**

```bash
# === PostgreSQL ===
POSTGRES_USER=launches_user
POSTGRES_PASSWORD=YOUR_STRONG_PASSWORD_HERE  # ← ОБЯЗАТЕЛЬНО измените
POSTGRES_DB=launches_db

# === JWT ===
JWT_SECRET=$(openssl rand -hex 32)  # ← Сгенерируйте новый

# === Telegram Bot Encryption ===
# КРИТИЧНО: Если этот ключ утерян, все боты перестанут работать
BOT_TOKEN_ENCRYPTION_KEY=pTvAJKmp9fs5V6i9lBpxE4Tnwrgd7cmfoBLxvEcvwj0=
# ИЛИ сгенерируйте новый: python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# === Telegram API (для парсинга каналов) ===
TELEGRAM_API_ID=your_api_id       # ← Получите на https://my.telegram.org/apps
TELEGRAM_API_HASH=your_api_hash   # ←

# === CORS (для production) ===
CORS_ORIGINS=https://launchesui.com,https://www.launchesui.com
```

### 1.3 Создание необходимых директорий

```bash
# Worker не требует дополнительных директорий (все в PostgreSQL)
# Но создадим для других сервисов

mkdir -p qdrant/data
mkdir -p lightrag/data/{rag_storage,inputs}
mkdir -p materials
mkdir -p telegram_sessions
```

---

## 🐳 Шаг 2: Запуск Docker Compose

### 2.1 Билд и запуск всех сервисов

```bash
# Билд всех контейнеров
docker compose build

# Запуск в detached mode
docker compose up -d

# Ожидайте 30-60 секунд для инициализации
```

### 2.2 Проверка статуса сервисов

```bash
# Проверьте все контейнеры
docker compose ps

# Ожидаемый вывод:
# NAME              STATUS        PORTS
# postgres          Up (healthy)
# qdrant            Up (healthy)
# lightrag          Up
# telegram-worker   Up (healthy)  ← НОВЫЙ СЕРВИС
# launches-ui       Up (healthy)
# nginx             Up            0.0.0.0:80->80/tcp, 0.0.0.0:443->443/tcp
# certbot           Up
```

### 2.3 Проверка логов

```bash
# Проверьте логи worker
docker compose logs telegram-worker

# Ожидаемые строки:
# telegram-worker  | INFO - Starting Telegram Bot Worker
# telegram-worker  | INFO - Creating database connection pool
# telegram-worker  | INFO - Worker started successfully. Active bots: 0, Polling bots: 0
# telegram-worker  | INFO - Starting database sync service
# telegram-worker  | INFO - Database sync started (interval: 10s)

# Проверьте логи backend
docker compose logs launches-ui | grep -i telegram

# Ожидаемые строки:
# launches-ui  | INFO - Telegram Worker URL: http://telegram-worker:8001
# launches-ui  | INFO - Telegram bot tables initialized successfully
```

---

## ✅ Шаг 3: Проверка работоспособности

### 3.1 Health checks

```bash
# 1. Проверьте worker напрямую (внутри Docker сети)
docker exec launches-ui curl -f http://telegram-worker:8001/worker/health

# Ожидаемый ответ:
# {"status":"healthy","active_bots":0,"polling_bots":0,"polling":false}

# 2. Проверьте backend
curl http://localhost:8000/health

# Ожидаемый ответ:
# {"status":"healthy",...}

# 3. Проверьте список ботов в worker
docker exec launches-ui curl http://telegram-worker:8001/worker/bots

# Ожидаемый ответ:
# {"bots":[],"count":0}
```

### 3.2 Проверка базы данных

```bash
# Подключитесь к PostgreSQL
docker exec -it postgres psql -U launches_user -d launches_db

# Проверьте таблицы
\dt

# Ожидаемые таблицы:
#  telegram_bots
#  bot_questions
#  bot_question_options
#  bot_responses

# Выход
\q
```

---

## 🤖 Шаг 4: Создание первого бота (через UI)

### 4.1 Регистрация первого пользователя

1. Откройте браузер: `http://your-server-ip` (или домен)
2. Зарегистрируйтесь (первый пользователь = `super_admin`)
3. Войдите в систему

### 4.2 Настройка API ключа (если нужен для LLM)

1. Перейдите: **Настройки** → **API ключ**
2. Введите ваш Polza.ai API ключ
3. Сохраните

### 4.3 Создание бота

1. Перейдите: **Боты** (раздел в навигации)
2. Нажмите **"Создать бота"**
3. Заполните:
   - **Название**: `Мой первый бот`
   - **Token**: Получите у [@BotFather](https://t.me/BotFather)
   - **Вопросы**: Добавьте минимум 1 вопрос с 2 вариантами ответов
4. Сохраните

### 4.4 Запуск бота

1. В интерфейсе ботов нажмите **"Запустить"**
2. Проверьте логи worker:

```bash
docker compose logs -f telegram-worker

# Ожидаемые строки:
# INFO - API: Adding/updating bot <bot-id>
# INFO - Adding bot <bot-id>
# INFO - Starting polling for new bot
# INFO - Bot <bot-id> added successfully
# INFO - Starting polling for 1 bot(s)
# INFO - Polling started
```

3. Проверьте статус:

```bash
docker exec launches-ui curl http://telegram-worker:8001/worker/bots

# Ожидаемый ответ:
# {
#   "bots": [
#     {
#       "bot_id": "...",
#       "active": true,
#       "polling": true,
#       "questions_count": 1
#     }
#   ],
#   "count": 1
# }
```

### 4.5 Тестирование бота

1. Откройте Telegram
2. Найдите вашего бота по username
3. Отправьте `/start`
4. Ответьте на вопросы
5. Проверьте ответы в UI: **Боты** → **Ответы**

---

## 🔍 Мониторинг и отладка

### Просмотр логов

```bash
# Worker логи (real-time)
docker compose logs -f telegram-worker

# Backend логи
docker compose logs -f launches-ui

# Все сервисы
docker compose logs -f
```

### Проверка использования ресурсов

```bash
# Мониторинг в реальном времени
docker stats

# Ожидаемое потребление:
# telegram-worker:  ~100-150MB RAM (без ботов)
# telegram-worker:  ~250-350MB RAM (5-10 ботов)
```

### Проверка подключения к БД

```bash
# Количество подключений
docker exec postgres psql -U launches_user -d launches_db -c "SELECT count(*) FROM pg_stat_activity WHERE datname='launches_db';"

# Worker должен держать 2-10 подключений (asyncpg pool)
```

### Отладка проблем

**Проблема 1: Worker не стартует**

```bash
# Проверьте логи
docker compose logs telegram-worker

# Частые причины:
# 1. PostgreSQL не готов → увеличьте start_period в healthcheck
# 2. Отсутствует BOT_TOKEN_ENCRYPTION_KEY в .env
# 3. Неверные POSTGRES_* переменные
```

**Проблема 2: Бот не отвечает**

```bash
# 1. Проверьте статус polling
docker exec launches-ui curl http://telegram-worker:8001/worker/bots

# 2. Проверьте логи worker
docker compose logs telegram-worker | grep -i error

# 3. Проверьте статус бота в БД
docker exec postgres psql -U launches_user -d launches_db -c "SELECT id, name, status FROM telegram_bots;"
```

**Проблема 3: Backend не видит worker**

```bash
# Проверьте сетевое подключение
docker exec launches-ui curl -v http://telegram-worker:8001/worker/health

# Если ошибка "Could not resolve host":
# - Проверьте, что оба контейнера в одной сети (launches-network)
# - Перезапустите: docker compose restart
```

---

## 🔄 Обновление и обслуживание

### Обновление кода

```bash
# 1. Остановите сервисы
docker compose down

# 2. Обновите код
git pull origin main

# 3. Пересоберите контейнеры (если изменился код worker)
docker compose build telegram-worker launches-ui

# 4. Запустите
docker compose up -d

# 5. Проверьте здоровье
docker compose ps
```

### Резервное копирование

```bash
# Создайте backup БД
docker exec postgres pg_dump -U launches_user -d launches_db > backup_$(date +%Y%m%d).sql

# Backup важен для:
# - telegram_bots (токены зашифрованы BOT_TOKEN_ENCRYPTION_KEY)
# - bot_responses (ответы пользователей)
```

### Восстановление из backup

```bash
# Восстановите БД
cat backup_20260205.sql | docker exec -i postgres psql -U launches_user -d launches_db

# Worker автоматически подхватит ботов из БД через DatabaseSyncService
```

---

## 📊 Масштабирование

### Вертикальное (один сервер)

**Worker поддерживает ~50 ботов на одном контейнере:**

- Увеличьте RAM: 4GB → 8GB
- Мониторьте `docker stats`
- При >40 ботах рассмотрите горизонтальное масштабирование

### Горизонтальное (несколько серверов)

Для >50 ботов требуется:

1. **Multiple Worker instances** с шардингом по `bot_id` или `admin_user_id`
2. **Service discovery** (Consul/etcd)
3. **Load balancer** перед worker API
4. **Shared PostgreSQL** (RDS/managed instance)

Или мигрируйте на **Webhooks** вместо polling:
- Нет ограничений на количество ботов
- Лучше масштабируется
- Требует публичный домен с SSL

---

## 🔐 Безопасность

### ✅ Реализованные меры

1. **Шифрование токенов**: Все bot tokens зашифрованы в БД (Fernet)
2. **Внутренняя сеть**: Worker API недоступен снаружи
3. **Multi-tenancy**: Изоляция данных по `admin_user_id`
4. **Healthchecks**: Автоматический перезапуск при сбоях

### ⚠️ Рекомендации

```bash
# 1. Используйте сильные пароли
POSTGRES_PASSWORD=$(openssl rand -base64 32)
JWT_SECRET=$(openssl rand -hex 32)

# 2. НЕ КОММИТЬТЕ .env в git
echo ".env" >> .gitignore

# 3. Ограничьте доступ к серверу
# Только SSH ключи, закройте пароль:
sudo nano /etc/ssh/sshd_config
# PasswordAuthentication no

# 4. Firewall
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw enable
```

---

## 📝 Чеклист деплоя

Перед запуском убедитесь:

- [ ] Docker и docker compose установлены
- [ ] Порты 80, 443 открыты
- [ ] `.env` создан и заполнен (особенно `BOT_TOKEN_ENCRYPTION_KEY`)
- [ ] `TELEGRAM_API_ID` и `TELEGRAM_API_HASH` получены
- [ ] `POSTGRES_PASSWORD` и `JWT_SECRET` сгенерированы
- [ ] Репозиторий склонирован
- [ ] `docker compose build` выполнен без ошибок
- [ ] `docker compose up -d` запущен
- [ ] Все контейнеры имеют статус `Up (healthy)`
- [ ] Health checks проходят успешно
- [ ] Таблицы `telegram_bots` существуют в БД
- [ ] Worker отвечает на `/worker/health`
- [ ] Backend видит worker (`grep telegram-worker logs`)
- [ ] Первый пользователь зарегистрирован
- [ ] Тестовый бот создан и запущен
- [ ] Бот отвечает в Telegram на `/start`

---

## 🆘 Получение помощи

### Логи для диагностики

При обращении за помощью предоставьте:

```bash
# 1. Статус всех контейнеров
docker compose ps > status.txt

# 2. Логи worker (последние 100 строк)
docker compose logs --tail=100 telegram-worker > worker_logs.txt

# 3. Логи backend
docker compose logs --tail=100 launches-ui > backend_logs.txt

# 4. Проверка здоровья
docker exec launches-ui curl http://telegram-worker:8001/worker/health > health.txt

# 5. Версии
docker --version > versions.txt
docker compose version >> versions.txt
```

### Контакты

- **GitHub Issues**: [Создайте issue](https://github.com/your-repo/issues)
- **Документация**: `/telegram_bot_worker/README.md`
- **Архитектура**: `/telegram_bot_worker/ARCHITECTURE.md`

---

## ✨ Готово!

Ваш Telegram Bot Worker развернут и готов к работе!

**Следующие шаги:**

1. Создайте несколько тестовых ботов
2. Настройте мониторинг (Grafana + Prometheus)
3. Настройте автоматический backup БД (cron)
4. Настройте SSL через certbot (если не сделано)

**Удачи! 🚀**
