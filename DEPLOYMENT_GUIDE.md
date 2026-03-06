# Launches UI — Руководство по деплою

Полная пошаговая инструкция для развёртывания Launches UI на Ubuntu VPS с Docker.

**Стек**: FastAPI + React + PostgreSQL + Qdrant + LightRAG + Nginx + Certbot

---

## Оглавление

- [Фаза 0: Получение API-ключей](#фаза-0-получение-api-ключей)
- [Фаза 1: Настройка DNS](#фаза-1-настройка-dns)
- [Фаза 2: Подготовка сервера](#фаза-2-подготовка-сервера)
- [Фаза 3: Получение кода](#фаза-3-получение-кода)
- [Фаза 4: Конфигурация окружения](#фаза-4-конфигурация-окружения)
- [Фаза 5: SSL-сертификат](#фаза-5-ssl-сертификат)
- [Фаза 6: Сборка и запуск](#фаза-6-сборка-и-запуск)
- [Фаза 7: Проверка работоспособности](#фаза-7-проверка-работоспособности)
- [Фаза 8: Первоначальная настройка приложения](#фаза-8-первоначальная-настройка-приложения)
- [Фаза 9: Послеустановочная настройка](#фаза-9-послеустановочная-настройка)
- [Фаза 10: Обновление](#фаза-10-обновление)
- [Устранение проблем](#устранение-проблем)
- [Справочник](#справочник)

---

## Фаза 0: Получение API-ключей

Получите все ключи **до** начала работы с сервером.

### 0.1 — OpenRouter (ОБЯЗАТЕЛЬНО — LLM + Embeddings)

1. Зарегистрируйтесь на https://openrouter.ai
2. Пополните баланс (~$10 для начала)
3. Перейдите в Settings → API Keys → Create Key
4. Сохраните ключ — это будет `OPENROUTER_API_KEY`

### 0.2 — Telegram API (ОБЯЗАТЕЛЬНО — парсинг каналов)

1. Перейдите на https://my.telegram.org/apps
2. Авторизуйтесь по номеру телефона
3. Создайте приложение (Application)
4. Сохраните `api_id` → это будет `TELEGRAM_API_ID`
5. Сохраните `api_hash` → это будет `TELEGRAM_API_HASH`

### 0.3 — Resend (ОБЯЗАТЕЛЬНО — верификация email)

1. Зарегистрируйтесь на https://resend.com
2. Добавьте домен `launchesui.com` и подтвердите его (Resend покажет нужные DNS-записи)
3. Создайте API Key → это будет `RESEND_API_KEY`
4. Email отправителя → `EMAIL_FROM=verify@launchesui.com`

### 0.4 — RunPod (ОПЦИОНАЛЬНО — транскрибация аудио/видео)

1. Зарегистрируйтесь на https://runpod.io
2. Создайте Serverless Endpoint с моделью Whisper
3. Сохраните `RUNPOD_API_KEY` и `RUNPOD_ENDPOINT_ID`

---

## Фаза 1: Настройка DNS

В DNS-панели вашего регистратора для домена `launchesui.com` создайте записи:

| Тип | Имя | Значение | TTL |
|-----|------|----------|-----|
| A | `@` | `<IP_СЕРВЕРА>` | 300 |
| A | `www` | `<IP_СЕРВЕРА>` | 300 |

Если используете Resend — также добавьте MX/TXT/CNAME записи, которые показывает панель Resend.

Проверьте распространение DNS:

```bash
dig launchesui.com +short        # Должен вернуть IP вашего сервера
dig www.launchesui.com +short    # Должен вернуть IP вашего сервера
```

> Если `dig` недоступен, можно проверить через https://dnschecker.org

---

## Фаза 2: Подготовка сервера

### Требования

- **ОС**: Ubuntu 22.04 или 24.04
- **RAM**: минимум 2 ГБ (рекомендуется 4 ГБ)
- **CPU**: 2 ядра
- **Диск**: минимум 10 ГБ свободного места
- **Порты**: 22 (SSH), 80 (HTTP), 443 (HTTPS)

### 2.1 — Подключитесь к серверу

```bash
ssh root@<IP_СЕРВЕРА>
```

### 2.2 — Обновите систему и установите базовые пакеты

```bash
apt update && apt upgrade -y
apt install -y curl git ufw ca-certificates gnupg
```

### 2.3 — Настройте фаервол (UFW)

```bash
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
ufw status
```

### 2.4 — Установите Docker

```bash
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh
rm get-docker.sh
```

Проверьте установку:

```bash
docker --version          # Должна быть >= 24.0
docker compose version    # Должна быть >= 2.20
```

> Если работаете не под root, добавьте пользователя в группу docker:
> ```bash
> usermod -aG docker $USER
> newgrp docker
> ```

### 2.5 — Установите Certbot

```bash
apt install -y certbot
```

### 2.6 — Безопасность SSH (рекомендуется)

Отключите вход по паролю (если используете SSH-ключ):

```bash
sed -i 's/#PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config
systemctl restart sshd
```

> **Важно**: убедитесь, что ваш SSH-ключ уже добавлен на сервер, прежде чем отключать вход по паролю!

---

## Фаза 3: Получение кода

### 3.1 — Создайте SSH-ключ для GitHub

```bash
ssh-keygen -t ed25519 -C "server-deploy" -f ~/.ssh/id_ed25519 -N ""
cat ~/.ssh/id_ed25519.pub
```

Скопируйте выведенный ключ и добавьте его в GitHub:
- GitHub → Settings → SSH and GPG keys → New SSH key (или Deploy Keys в репозитории)

Проверьте подключение:

```bash
ssh -T git@github.com
```

### 3.2 — Клонируйте репозиторий

```bash
cd /opt
git clone git@github.com:<ВАШ_ПОЛЬЗОВАТЕЛЬ>/Launches_UI.git
cd /opt/Launches_UI
```

> Если работаете не под root:
> ```bash
> sudo git clone git@github.com:<ВАШ_ПОЛЬЗОВАТЕЛЬ>/Launches_UI.git
> sudo chown -R $USER:$USER /opt/Launches_UI
> ```

### 3.3 — Создайте директории для данных

```bash
mkdir -p qdrant/data
mkdir -p lightrag/data/rag_storage
mkdir -p lightrag/data/inputs
mkdir -p materials
mkdir -p telegram_sessions
mkdir -p media
```

---

## Фаза 4: Конфигурация окружения

### 4.1 — Сгенерируйте секреты

Выполните эти команды и сохраните результаты — они понадобятся ниже:

```bash
# Пароль PostgreSQL
openssl rand -base64 32

# JWT секрет
openssl rand -hex 32

# Ключ шифрования токенов ботов (Fernet)
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# Секрет аутентификации Worker
openssl rand -hex 32
```

> Если `python3` не содержит модуль `cryptography`, установите его:
> ```bash
> apt install -y python3-pip
> pip3 install cryptography
> ```

### 4.2 — Создайте файл `.env`

```bash
cp .env.example .env
nano .env
```

Заполните файл следующим содержимым (подставьте сгенерированные значения и ваши API-ключи):

```bash
# ============================================
# DATABASE (PostgreSQL)
# ============================================
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER=launches_user
POSTGRES_PASSWORD=<ВСТАВЬТЕ_СГЕНЕРИРОВАННЫЙ_ПАРОЛЬ>
POSTGRES_DB=launches_db

# ============================================
# JWT AUTHENTICATION
# ============================================
JWT_SECRET=<ВСТАВЬТЕ_СГЕНЕРИРОВАННЫЙ_JWT_СЕКРЕТ>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=43200

# ============================================
# OPENROUTER API (LLM + Embeddings)
# ============================================
OPENROUTER_API_KEY=<ВАШ_КЛЮЧ_OPENROUTER>
OPENROUTER_API_URL=https://openrouter.ai/api/v1

# ============================================
# TELEGRAM API
# ============================================
TELEGRAM_API_ID=<ВАШ_TELEGRAM_API_ID>
TELEGRAM_API_HASH=<ВАШ_TELEGRAM_API_HASH>

# ============================================
# QDRANT (Vector Database)
# ============================================
QDRANT_URL=http://qdrant:6333

# ============================================
# LIGHTRAG
# ============================================
LIGHTRAG_URL=http://lightrag:9621

# ============================================
# CORS ORIGINS
# ============================================
# КРИТИЧЕСКИ ВАЖНО: укажите реальные домены!
CORS_ORIGINS=https://launchesui.com,https://www.launchesui.com

# ============================================
# TELEGRAM BOT ENCRYPTION
# ============================================
BOT_TOKEN_ENCRYPTION_KEY=<ВСТАВЬТЕ_СГЕНЕРИРОВАННЫЙ_FERNET_КЛЮЧ>

# ============================================
# WORKER API AUTHENTICATION
# ============================================
WORKER_AUTH_SECRET=<ВСТАВЬТЕ_СГЕНЕРИРОВАННЫЙ_СЕКРЕТ_WORKER>

# ============================================
# EMAIL (Resend)
# ============================================
RESEND_API_KEY=<ВАШ_КЛЮЧ_RESEND>
EMAIL_FROM=verify@launchesui.com
EMAIL_FROM_NAME=Launches UI

# ============================================
# RUNPOD (транскрибация, опционально)
# ============================================
RUNPOD_API_KEY=<ВАШ_КЛЮЧ_RUNPOD_ИЛИ_ОСТАВЬТЕ_ПУСТЫМ>
RUNPOD_ENDPOINT_ID=<ВАШ_ENDPOINT_RUNPOD_ИЛИ_ОСТАВЬТЕ_ПУСТЫМ>

# ============================================
# ПОРТЫ (оставьте по умолчанию)
# ============================================
LAUNCHES_UI_PORT=8000
QDRANT_PORT=6333
QDRANT_GRPC_PORT=6334
LIGHTRAG_PORT=9621

# ============================================
# DEBUG
# ============================================
DEBUG=false
```

### 4.3 — Создайте файл `lightrag/.env`

```bash
cp lightrag/.env.example lightrag/.env
nano lightrag/.env
```

Найдите и замените два значения API-ключей (используйте тот же `OPENROUTER_API_KEY`):

```bash
# Найдите строку:
LLM_BINDING_API_KEY=your_openrouter_api_key
# Замените на:
LLM_BINDING_API_KEY=<ВАШ_КЛЮЧ_OPENROUTER>

# Найдите строку:
EMBEDDING_BINDING_API_KEY=your_openrouter_api_key
# Замените на:
EMBEDDING_BINDING_API_KEY=<ВАШ_КЛЮЧ_OPENROUTER>
```

Остальные параметры в `lightrag/.env` оставьте без изменений.

### 4.4 — Защитите файлы с секретами

```bash
chmod 600 .env lightrag/.env
```

---

## Фаза 5: SSL-сертификат

Nginx не запустится без SSL-сертификатов. Получите их **до** запуска Docker.

### 5.1 — Убедитесь, что порт 80 свободен

```bash
lsof -i :80
```

Если порт занят — остановите процесс, который его использует.

### 5.2 — Получите сертификат

```bash
certbot certonly --standalone \
  -d launchesui.com \
  -d www.launchesui.com \
  --agree-tos \
  --email ваш@email.com \
  --non-interactive
```

### 5.3 — Проверьте результат

```bash
ls /etc/letsencrypt/live/launchesui.com/
```

Должны быть файлы: `fullchain.pem`, `privkey.pem`, `cert.pem`, `chain.pem`.

---

## Фаза 6: Сборка и запуск

### 6.1 — Соберите образы

```bash
cd /opt/Launches_UI
docker compose build
```

> Первая сборка занимает 5–15 минут (скачивание базовых образов, установка зависимостей).

### 6.2 — Запустите все сервисы

```bash
docker compose up -d
```

### 6.3 — Дождитесь готовности

Docker Compose автоматически управляет порядком запуска через `depends_on` + healthcheck:

```
PostgreSQL (pg_isready) → healthy
    ↓
Qdrant (TCP 6333) → healthy
    ↓
LightRAG → started
    ↓
Telegram Worker (/worker/health) → healthy
    ↓
Launches UI (/health) → healthy
    ↓
Nginx → слушает порты 80/443
Certbot → автообновление каждые 12 часов
```

### 6.4 — Перезагрузите Nginx

```bash
docker exec nginx nginx -s reload
```

> **Важно**: это нужно делать после каждого пересоздания контейнеров — Nginx кеширует IP-адреса upstream-сервисов.

---

## Фаза 7: Проверка работоспособности

### 7.1 — Статус контейнеров

```bash
docker compose ps
```

Ожидаемый результат: все сервисы в состоянии `Up (healthy)`.

### 7.2 — Health-check'и

```bash
# Backend (изнутри Docker-сети)
docker exec launches-ui curl -sf http://localhost:8000/health

# Telegram Worker
docker exec launches-ui curl -sf http://telegram-worker:8001/worker/health

# Qdrant
docker exec launches-ui curl -sf http://qdrant:6333/collections

# HTTPS (снаружи)
curl -sf https://launchesui.com/health
```

### 7.3 — База данных

```bash
docker exec -it postgres psql -U launches_user -d launches_db -c '\dt'
```

Должно быть ~20 таблиц (`users`, `experts`, `folders`, `telegram_bots` и т.д.).

### 7.4 — Логи (если что-то не работает)

```bash
# Все сервисы
docker compose logs -f

# Конкретный сервис
docker compose logs -f launches-ui
docker compose logs -f telegram-worker
docker compose logs -f postgres
docker compose logs -f nginx
docker compose logs -f lightrag

# Последние 100 строк
docker compose logs --tail 100 launches-ui
```

### 7.5 — Браузер

Откройте https://launchesui.com — должна отобразиться страница входа/регистрации.

---

## Фаза 8: Первоначальная настройка приложения

### 8.1 — Регистрация первого пользователя

1. Откройте https://launchesui.com
2. Нажмите «Регистрация»
3. Введите email и пароль
4. Подтвердите email (код придёт через Resend)
5. Войдите в приложение

### 8.2 — Назначение роли администратора

```bash
docker exec -it postgres psql -U launches_user -d launches_db
```

В psql выполните:

```sql
UPDATE users SET role = 'super_admin' WHERE email = 'ваш@email.com';
```

Выйдите из psql:

```
\q
```

> После этого перезайдите в приложение — появятся разделы администрирования.

---

## Фаза 9: Послеустановочная настройка

### 9.1 — Автоматический бэкап базы данных

Создайте директорию для бэкапов:

```bash
mkdir -p /opt/backups
```

Откройте crontab:

```bash
crontab -e
```

Добавьте две строки:

```
# Ежедневный бэкап в 3:00
0 3 * * * docker exec postgres pg_dump -U launches_user -d launches_db | gzip > /opt/backups/launches_$(date +\%Y\%m\%d).sql.gz

# Удаление бэкапов старше 30 дней
0 4 * * * find /opt/backups -name "launches_*.sql.gz" -mtime +30 -delete
```

Проверьте, что задание добавлено:

```bash
crontab -l
```

### 9.2 — Мониторинг ресурсов

```bash
docker stats
```

Ожидаемое потребление RAM:

| Сервис | RAM |
|--------|-----|
| postgres | ~100–200 МБ |
| qdrant | ~200–500 МБ |
| lightrag | ~300–500 МБ |
| launches-ui | ~200–400 МБ |
| telegram-worker | ~100–150 МБ |
| nginx | ~10–20 МБ |
| **Итого** | **~1–2 ГБ** |

### 9.3 — Ротация логов Docker

По умолчанию логи Docker растут неограниченно. Создайте/отредактируйте файл:

```bash
nano /etc/docker/daemon.json
```

Вставьте содержимое:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Перезапустите Docker:

```bash
systemctl restart docker
```

> **Внимание**: перезапуск Docker остановит все контейнеры. Они автоматически запустятся благодаря `restart: unless-stopped`.

---

## Фаза 10: Обновление

### 10.1 — Стандартное обновление

```bash
cd /opt/Launches_UI

# 1. Создайте бэкап перед обновлением
docker exec postgres pg_dump -U launches_user -d launches_db | gzip > /opt/backups/launches_pre_update_$(date +%Y%m%d_%H%M%S).sql.gz

# 2. Получите новый код
git pull origin main

# 3. Пересоберите изменённые сервисы
docker compose build launches-ui telegram-worker

# 4. Перезапустите
docker compose up -d

# 5. КРИТИЧЕСКИ ВАЖНО: обновите кеш Nginx
docker exec nginx nginx -s reload

# 6. Проверьте статус
docker compose ps
curl -sf https://launchesui.com/health
```

### 10.2 — Полная пересборка всех сервисов

Если обновились Dockerfile'ы LightRAG, Qdrant или другие базовые образы:

```bash
docker compose build
docker compose up -d
docker exec nginx nginx -s reload
```

### 10.3 — Обновление без git pull

Если вы вручную изменили файлы и хотите просто пересобрать:

```bash
docker compose build launches-ui telegram-worker
docker compose up -d
docker exec nginx nginx -s reload
```

---

## Устранение проблем

### Таблица частых проблем

| Проблема | Причина | Решение |
|----------|---------|---------|
| **502 Bad Gateway** | Nginx закешировал старый IP контейнера | `docker exec nginx nginx -s reload` |
| **Сайт не открывается по HTTPS** | Нет SSL-сертификата | Проверьте Фазу 5, выполните `certbot certificates` |
| **Worker не запускается** | Не указан `BOT_TOKEN_ENCRYPTION_KEY` или `WORKER_AUTH_SECRET` | Проверьте `.env` |
| **401 на все запросы** | Неверный `JWT_SECRET` (менялся после создания токенов) | Проверьте `.env`, пользователям перелогиниться |
| **CORS-ошибки в браузере** | `CORS_ORIGINS` не совпадает с доменом | Добавьте `https://launchesui.com` в `.env` |
| **Email не приходит** | Невалидный `RESEND_API_KEY` или домен не подтверждён | Настройте Resend + DNS-записи |
| **LLM не отвечает** | Невалидный `OPENROUTER_API_KEY` или нулевой баланс | Проверьте ключ и баланс на openrouter.ai |
| **Database connection refused** | PostgreSQL не здоров | `docker compose logs postgres` |
| **WebSocket обрывается** | Таймаут Nginx или ограничение single-worker | Проверьте таймауты в `nginx/nginx.conf` |
| **LightRAG не отвечает** | Не указан API-ключ в `lightrag/.env` | Проверьте `LLM_BINDING_API_KEY` и `EMBEDDING_BINDING_API_KEY` |
| **Контейнер в статусе Restarting** | Ошибка при запуске | `docker compose logs <имя_сервиса>` |

### Команды отладки

```bash
# Логи всех сервисов (в реальном времени)
docker compose logs -f

# Логи конкретного сервиса
docker compose logs -f launches-ui
docker compose logs -f telegram-worker
docker compose logs -f postgres
docker compose logs -f nginx
docker compose logs -f lightrag

# Зайти в контейнер
docker exec -it launches-ui bash
docker exec -it postgres psql -U launches_user -d launches_db

# Проверка связности между сервисами
docker exec launches-ui curl -sf http://telegram-worker:8001/worker/health
docker exec launches-ui curl -sf http://qdrant:6333/collections
docker exec launches-ui curl -sf http://lightrag:9621/

# Использование ресурсов
docker stats

# Место на диске
df -h
docker system df
```

### Восстановление из бэкапа

```bash
# Посмотреть доступные бэкапы
ls -la /opt/backups/

# Восстановить из бэкапа
gunzip -c /opt/backups/launches_20260306.sql.gz | docker exec -i postgres psql -U launches_user -d launches_db
```

### Полный сброс (УНИЧТОЖАЕТ ВСЕ ДАННЫЕ)

```bash
docker compose down -v    # Удаляет все тома (данные)!
docker compose up -d      # Чистый запуск
docker exec nginx nginx -s reload
```

---

## Справочник

### Архитектура

```
Интернет
    ↓
Nginx (80/443) — SSL-терминация, обратный прокси
    ↓
Launches UI (8000) — FastAPI + React SPA
    ↓ ↓ ↓
    │ │ └── LightRAG (9621) — RAG-сервис
    │ └──── Qdrant (6333) — Векторная БД
    └────── Telegram Worker (8001) — Бот-поллинг
                ↓
            PostgreSQL (5432) — Основная БД
```

Все сервисы находятся во внутренней Docker-сети. Только Nginx доступен извне.

### Карта портов (Production)

| Порт | Сервис | Доступ |
|------|--------|--------|
| 80 | Nginx (HTTP → HTTPS редирект) | Публичный |
| 443 | Nginx (HTTPS) | Публичный |
| 8000 | Launches UI | Только внутри Docker |
| 8001 | Telegram Worker | Только внутри Docker |
| 6333 | Qdrant | Только внутри Docker |
| 9621 | LightRAG | Только внутри Docker |
| 5432 | PostgreSQL | Только внутри Docker |

### Критические файлы

| Файл | Назначение |
|------|------------|
| `docker-compose.yml` | Конфигурация production-сервисов |
| `Dockerfile` | Multi-stage: сборка React + Python backend |
| `telegram_bot_worker/Dockerfile` | Образ Telegram Worker |
| `lightrag/Dockerfile` | Образ LightRAG |
| `nginx/nginx.conf` | SSL, обратный прокси, WebSocket |
| `.env` | Все секреты и конфигурация |
| `lightrag/.env` | Конфигурация LightRAG |
| `.env.example` | Шаблон .env с описаниями всех переменных |
| `lightrag/.env.example` | Шаблон lightrag/.env |

### Чеклист деплоя

- [ ] API-ключи получены (OpenRouter, Telegram, Resend)
- [ ] DNS A-записи настроены (`launchesui.com` + `www`)
- [ ] Сервер подготовлен (Docker, UFW, Certbot)
- [ ] Код склонирован в `/opt/Launches_UI`
- [ ] Директории данных созданы
- [ ] `.env` заполнен реальными значениями
- [ ] `lightrag/.env` заполнен (API-ключи OpenRouter)
- [ ] SSL-сертификат получен
- [ ] `docker compose build` завершился успешно
- [ ] `docker compose up -d` запущен
- [ ] Все контейнеры healthy (`docker compose ps`)
- [ ] `curl https://launchesui.com/health` возвращает OK
- [ ] Приложение открывается в браузере
- [ ] Первый пользователь зарегистрирован
- [ ] Роль admin назначена
- [ ] Cron-задание бэкапа настроено
- [ ] Ротация логов Docker настроена
