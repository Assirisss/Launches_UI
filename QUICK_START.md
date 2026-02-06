# 🚀 Quick Start - Telegram Bot Worker

## Предварительная проверка

```bash
# Запустите тестовый скрипт
./test_deployment.sh

# Если все ✓ зеленые - можно деплоить
# Если есть ✗ красные - исправьте ошибки
```

---

## 5 шагов до запуска

### 1️⃣ Создайте .env файл

```bash
cp .env.example .env
```

### 2️⃣ Отредактируйте обязательные переменные

```bash
nano .env
```

**МИНИМУМ что нужно изменить:**

```bash
# Сгенерируйте пароль БД
POSTGRES_PASSWORD=$(openssl rand -base64 32)

# Сгенерируйте JWT секрет
JWT_SECRET=$(openssl rand -hex 32)

# Оставьте как есть (или сгенерируйте новый)
BOT_TOKEN_ENCRYPTION_KEY=pTvAJKmp9fs5V6i9lBpxE4Tnwrgd7cmfoBLxvEcvwj0=

# Получите на https://my.telegram.org/apps
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash

# Для production
CORS_ORIGINS=https://yourdomain.com
```

### 3️⃣ Запустите Docker Compose

```bash
docker compose build
docker compose up -d
```

### 4️⃣ Проверьте статус (подождите 30-60 сек)

```bash
docker compose ps
```

**Ожидаемый результат:**

```
NAME              STATUS
postgres          Up (healthy)
telegram-worker   Up (healthy)  ← НОВЫЙ СЕРВИС
launches-ui       Up (healthy)
nginx             Up
...
```

### 5️⃣ Проверьте логи

```bash
# Worker логи
docker compose logs telegram-worker

# Ожидаемые строки:
# ✓ "Worker started successfully"
# ✓ "Database sync started"
# ✓ "Active bots: 0, Polling bots: 0"

# Backend логи
docker compose logs launches-ui | grep -i telegram

# Ожидаемые строки:
# ✓ "Telegram Worker URL: http://telegram-worker:8001"
# ✓ "Telegram bot tables initialized successfully"
```

---

## Тест в браузере

1. Откройте `http://your-server-ip`
2. Зарегистрируйтесь (первый пользователь = admin)
3. Перейдите: **Боты** → **Создать бота**
4. Получите bot token у [@BotFather](https://t.me/BotFather):
   - `/newbot`
   - Введите имя бота
   - Введите username (например: `my_survey_bot`)
   - Скопируйте токен
5. Заполните форму:
   - **Название**: Мой первый бот
   - **Token**: вставьте токен
   - **Вопросы**: добавьте минимум 1 вопрос с 2 вариантами
6. Нажмите **Сохранить**
7. Нажмите **Запустить**
8. Проверьте логи:

```bash
docker compose logs -f telegram-worker

# Ожидаемое:
# ✓ "Adding bot <bot-id>"
# ✓ "Starting polling for 1 bot(s)"
# ✓ "Polling started"
```

9. Откройте Telegram → найдите вашего бота → отправьте `/start`
10. Ответьте на вопросы
11. Проверьте ответы в UI: **Боты** → **Ответы**

---

## Полезные команды

```bash
# Перезапуск Worker
docker compose restart telegram-worker

# Просмотр логов (real-time)
docker compose logs -f telegram-worker

# Проверка ресурсов
docker stats telegram-worker

# Подключение к БД
docker exec -it postgres psql -U launches_user -d launches_db
```

---

## Документация

- **Полная инструкция**: [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)
- **Чеклист**: [DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md)
- **Архитектура**: [telegram_bot_worker/ARCHITECTURE.md](telegram_bot_worker/ARCHITECTURE.md)

**Готово! 🎉**
