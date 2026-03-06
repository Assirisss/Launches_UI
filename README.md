# Launches UI

Полнофункциональная платформа для продюсеров запусков с AI-ассистентом, системой управления экспертами, генерацией контента и аналитикой.

## 🎯 Основные возможности

### 👥 Управление пользователями и админ-панель
- Регистрация и аутентификация (JWT)
- Первый пользователь автоматически получает права администратора
- Админ-панель для управления системными промптами
- Настройки API ключей для каждого пользователя

### 🎓 Работа с экспертами
- Добавление экспертов (имя, ниша, Telegram, YouTube)
- **Парсинг Telegram каналов** (за последние 6 месяцев)
- **AI-анализ экспертов** (5 структурированных блоков):
  - Профиль эксперта
  - Продуктовая линейка
  - Сильные стороны
  - Стиль и ценности
  - Контекст для оффера
- **Умная фильтрация постов** по вовлеченности (топ-50 постов)
- Генерация персонализированных офферов на основе анализа

### 📝 Генерация контента
- Генерация постов с AI
- Контент-планы
- Проверка грамматики
- Отработка возражений

### 📚 Библиотека знаний (RAG)
- Загрузка книг и документов (PDF, TXT, MD)
- Векторный поиск по библиотеке (Qdrant)
- Интеграция с LightRAG для продвинутого RAG

### 🎙️ Работа с медиа
- Транскрибация аудио/видео (WebSocket)
- Управление материалами
- Хранение и организация контента

## 🚀 Начало работы

### Требования

- Python 3.12+
- Node.js 20+
- Docker & Docker Compose
- Poetry

### Быстрый старт с Docker (рекомендуется)

1. Клонируйте репозиторий:
```bash
git clone <repository-url>
cd Launches_UI
```

2. Создайте `.env` файл (см. раздел "Конфигурация")

3. Запустите через Docker Compose:
```bash
docker-compose up -d
```

4. Откройте приложение: `http://localhost:8000`

5. Зарегистрируйте первого пользователя (получит права администратора)

### Разработка (без Docker)

#### Backend (FastAPI)

1. Установите зависимости:
```bash
poetry install
poetry shell
```

2. Запустите PostgreSQL и Qdrant (через Docker или локально)

3. Создайте `.env` файл

4. Запустите сервер:
```bash
poetry run uvicorn backend.app.main:app --reload
```

API будет доступно по адресу: `http://localhost:8000`

#### Frontend (React + Vite)

1. Перейдите в директорию frontend:
```bash
cd frontend
npm install
```

2. Запустите dev-сервер:
```bash
npm run dev
```

Frontend будет доступен по адресу: `http://localhost:5173`

#### Быстрый запуск (оба сервера одной командой)

```bash
./dev.sh
```

## 📁 Структура проекта

```
Launches_UI/
├── backend/                    # Backend (FastAPI)
│   └── app/
│       ├── main.py            # Точка входа
│       ├── routers/           # API endpoints
│       │   ├── auth.py        # Аутентификация
│       │   ├── admin.py       # Админ-панель
│       │   ├── experts.py     # Работа с экспертами
│       │   ├── materials.py   # Материалы
│       │   ├── offers.py      # Офферы
│       │   ├── posts.py       # Генерация постов
│       │   ├── content_plan.py # Контент-планы
│       │   ├── books.py       # Библиотека (RAG)
│       │   ├── lightrag.py    # LightRAG интеграция
│       │   ├── transcription.py # Транскрибация
│       │   ├── objections.py  # Возражения
│       │   ├── grammar.py     # Грамматика
│       │   ├── settings.py    # Настройки пользователя
│       │   └── health.py      # Health checks
│       ├── services/          # Бизнес-логика
│       │   ├── expert_service.py
│       │   ├── telegram_parser.py
│       │   ├── llm_service.py
│       │   ├── user_service.py
│       │   ├── material_service.py
│       │   └── ...
│       ├── models/            # Pydantic модели
│       └── core/              # Конфигурация и утилиты
│           ├── config.py
│           ├── security.py
│           └── dependencies.py
├── frontend/                   # Frontend (React + Vite)
│   ├── src/
│   │   ├── components/        # React компоненты
│   │   │   ├── ExpertDetail.jsx
│   │   │   ├── AdminPanel.jsx
│   │   │   ├── Materials.jsx
│   │   │   └── ...
│   │   ├── App.jsx
│   │   └── main.jsx
│   └── package.json
├── lightrag/                   # LightRAG сервис
├── docker-compose.yml          # Docker Compose конфигурация
├── Dockerfile                  # Docker образ приложения
├── pyproject.toml              # Poetry зависимости
├── .env.example                # Пример переменных окружения
└── README.md
```

## 🛠 Технологии

### Backend
- **FastAPI** - веб-фреймворк
- **Python 3.12+**
- **Poetry** - управление зависимостями
- **PostgreSQL** - основная база данных
- **asyncpg** - асинхронный PostgreSQL драйвер
- **Qdrant** - векторная база данных
- **Telethon** - парсинг Telegram каналов
- **python-jose** - JWT аутентификация
- **passlib + bcrypt** - хеширование паролей

### Frontend
- **React 18** - UI фреймворк
- **Vite** - сборщик
- **React Router** - маршрутизация
- **Axios** - HTTP клиент
- **React Sigma** - визуализация графов

### AI & ML
- **OpenRouter** - API для LLM и эмбеддингов
- **LightRAG** - продвинутый RAG
- **Tiktoken** - подсчет токенов

## ⚙️ Конфигурация

Создайте `.env` файл в корне проекта:

```env
# PostgreSQL
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER=launches_user
POSTGRES_PASSWORD=secure_password_change_me
POSTGRES_DB=launches_db

# JWT Authentication
JWT_SECRET=your-super-secret-jwt-key-min-32-characters
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=43200

# OpenRouter API (LLM + Embeddings)
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_API_URL=https://openrouter.ai/api/v1

# Telegram (получите на https://my.telegram.org/apps)
TELEGRAM_API_ID=your_telegram_api_id
TELEGRAM_API_HASH=your_telegram_api_hash
TELEGRAM_SESSION_NAME=session_name

# Qdrant
QDRANT_URL=http://qdrant:6333

# LightRAG
LIGHTRAG_URL=http://lightrag:9621

# CORS (для production укажите свой домен)
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,http://localhost:8000

# Ports (опционально)
LAUNCHES_UI_PORT=8000
QDRANT_PORT=6333
LIGHTRAG_PORT=9621
```

См. `.env.example` для полного списка переменных.

## 🐳 Docker

### Сервисы

- **launches-ui** - основное приложение (порт 8000)
- **postgres** - PostgreSQL база данных (порт 5432)
- **lightrag** - LightRAG сервис (порт 9621)
- **qdrant** - Qdrant векторная БД (порт 6333)

### Команды

```bash
# Запуск всех сервисов
docker-compose up -d

# Просмотр логов
docker-compose logs -f

# Остановка
docker-compose down

# Пересборка после изменений
docker-compose up -d --build

# Очистка volumes (ОСТОРОЖНО: удалит все данные!)
docker-compose down -v
```

## 📚 API Endpoints

### Аутентификация
- `POST /auth/register` - Регистрация
- `POST /auth/login` - Вход
- `GET /auth/me` - Текущий пользователь

### Эксперты
- `GET /experts` - Список экспертов
- `POST /experts` - Создать эксперта
- `GET /experts/{id}` - Детали эксперта
- `PUT /experts/{id}` - Обновить эксперта
- `DELETE /experts/{id}` - Удалить эксперта
- `POST /experts/{id}/parse-telegram` - Парсить Telegram (6 месяцев)
- `GET /experts/{id}/telegram-posts` - Получить посты
- `POST /experts/{id}/analyze` - Анализ эксперта (AI)
- `POST /experts/{id}/generate-offer` - Генерация оффера

### Материалы
- `GET /materials` - Список материалов
- `POST /materials` - Загрузить материал
- `DELETE /materials/{id}` - Удалить материал
- `GET /materials/{id}/download` - Скачать файл

### Контент
- `POST /posts/generate` - Генерация постов
- `GET /content-plans` - Контент-планы
- `POST /offers` - Создать оффер

### Библиотека (RAG)
- `POST /books/upload` - Загрузить книгу
- `POST /books/upload-file` - Загрузить файл
- `POST /books/search` - Поиск по книгам
- `GET /books/collections` - Список коллекций

### Админ
- `GET /admin/system-prompts` - Системные промпты
- `PUT /admin/system-prompts/{id}` - Обновить промпт

### Утилиты
- `GET /health` - Health check
- `POST /grammar/check` - Проверка грамматики
- `POST /objections/handle` - Отработка возражений
- `WS /transcribe` - WebSocket транскрибация

## 🔐 Безопасность

- JWT токены для аутентификации
- Bcrypt для хеширования паролей
- CORS настроен через переменные окружения
- Секреты хранятся в `.env` (не коммитится в git)
- Первый пользователь = администратор
- Healthchecks для всех сервисов

## 🚀 Production Deployment

См. `DEPLOYMENT.md` для детальных инструкций по деплою на сервер.

Основные шаги:
1. Настройте `.env` с production значениями
2. Сгенерируйте новый `JWT_SECRET`
3. Настройте `CORS_ORIGINS` для вашего домена
4. Используйте `docker-compose` для запуска

## 📝 Лицензия

MIT

## 🤝 Контрибьюция

Pull requests приветствуются! Для больших изменений сначала откройте issue.

---

**Разработано для продюсеров запусков** ❤️
