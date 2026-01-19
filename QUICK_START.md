# Quick Start - Launches UI

## Быстрый запуск с Docker (Рекомендуется)

### 1. Создайте `.env` файл

```bash
# Database
DATABASE_URL=postgresql://postgres:password@db:5432/launches_db

# JWT
JWT_SECRET=your-secret-key-change-me
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=43200

# Resend Email (для верификации)
RESEND_API_KEY=re_gYyyZWgV_GCJithCgrzbnVhtDd8xSxSxW
EMAIL_FROM=onboarding@resend.dev
EMAIL_FROM_NAME="Launches UI"

# Qdrant
QDRANT_URL=http://qdrant:6333
```

### 2. Запустите Docker Compose

```bash
docker-compose up --build
```

### 3. Откройте браузер

```
http://localhost:8000
```

Готово! 🎉

## Локальная разработка с Poetry

### 1. Установите Poetry

```bash
curl -sSL https://install.python-poetry.org | python3 -
```

### 2. Установите зависимости

```bash
# Backend
poetry install

# Frontend
cd frontend
npm install
```

### 3. Создайте `.env` файл

Тот же самый, но с локальными URL:

```bash
DATABASE_URL=postgresql://postgres:password@localhost:5432/launches_db
QDRANT_URL=http://localhost:6333
# ... остальное как в Docker версии
```

### 4. Запустите сервисы

```bash
# PostgreSQL и Qdrant (через Docker)
docker-compose up db qdrant

# Backend (в отдельном терминале)
poetry run uvicorn backend.app.main:app --reload

# Frontend (в отдельном терминале)
cd frontend
npm run dev
```

## Что установлено?

✅ **Backend:**
- FastAPI с Poetry
- PostgreSQL для данных
- Qdrant для векторного поиска
- Email верификация через Resend
- Rate limiting для защиты
- JWT аутентификация

✅ **Frontend:**
- React + Vite
- React Router
- Axios для API
- Современный UI

## Первый пользователь

При первой регистрации пользователь автоматически становится **admin**.

1. Перейдите на `/register`
2. Зарегистрируйтесь с email
3. Введите 6-значный код из email
4. Готово!

Если Resend не настроен - код будет в логах сервера:
```
INFO: 🔐 VERIFICATION CODE for user@example.com: 123456
```

## Структура проекта

```
launches_ui/
├── backend/
│   └── app/
│       ├── main.py              # FastAPI приложение
│       ├── models/              # Pydantic модели
│       ├── routers/             # API endpoints
│       └── services/            # Бизнес логика
├── frontend/
│   └── src/
│       ├── components/          # React компоненты
│       ├── api/                 # API клиенты
│       └── App.jsx              # Главный компонент
├── pyproject.toml               # Poetry зависимости
├── docker-compose.yml           # Docker конфигурация
└── .env                         # Переменные окружения
```

## Полезные команды

### Docker

```bash
# Запустить
docker-compose up

# Пересобрать
docker-compose up --build

# Остановить
docker-compose down

# Логи
docker-compose logs -f backend

# Войти в контейнер
docker-compose exec backend bash
```

### Poetry

```bash
# Установить зависимости
poetry install

# Добавить пакет
poetry add package-name

# Обновить зависимости
poetry update

# Запустить команду
poetry run python script.py

# Shell в виртуальном окружении
poetry shell
```

### Database

```bash
# Подключиться к PostgreSQL (в Docker)
docker-compose exec db psql -U postgres -d launches_db

# Посмотреть таблицы
\dt

# Посмотреть пользователей
SELECT * FROM users;
```

## Troubleshooting

### Порты заняты

Измените порты в `docker-compose.yml`:
```yaml
ports:
  - "8001:8000"  # Вместо 8000:8000
```

### Email не приходят

Проверьте:
1. `RESEND_API_KEY` в `.env`
2. Логи сервера (код будет там)
3. Спам папку

### База данных не создается

```bash
# Пересоздать volumes
docker-compose down -v
docker-compose up --build
```

## Дополнительная документация

- [RESEND_SETUP.md](RESEND_SETUP.md) - Настройка email
- [EMAIL_VERIFICATION_SETUP.md](EMAIL_VERIFICATION_SETUP.md) - Система верификации
- [ARCHITECTURE_NOTES.md](ARCHITECTURE_NOTES.md) - Архитектура проекта
