# Launches UI

UI интерфейс для продюсеров запусков.

## 🚀 Начало работы

### Требования

- Python 3.12+
- Poetry
- Git

### Установка

1. Клонируйте репозиторий:
```bash
git clone <repository-url>
cd Launches_UI
```

2. Установите зависимости через Poetry:
```bash
poetry install
```

3. Активируйте виртуальное окружение:
```bash
poetry shell
```

### Разработка

#### Быстрый старт (рекомендуемый)
Запуск обоих серверов (backend + frontend) одной командой:
```bash
./dev.sh
```

#### Backend (FastAPI)
Запуск приложения:
```bash
poetry run uvicorn main:app --reload
```

#### Frontend (React)
Установка зависимостей:
```bash
cd frontend
npm install
```

Запуск в режиме разработки:
```bash
npm run dev
```

Сборка для продакшена:
```bash
npm run build
```

## 📁 Структура проекта

```
Launches_UI/
├── backend/                    # ⚡ ГЛАВНЫЙ МОДУЛЬ FastAPI
│   └── app/
│       ├── main.py            # Точка входа приложения
│       ├── routers/           # API endpoints
│       │   ├── books.py       # Библиотека книг (Qdrant)
│       │   ├── posts.py       # Генерация постов
│       │   ├── experts.py     # Работа с экспертами
│       │   ├── objections.py  # Отработка возражений
│       │   ├── transcription.py # Транскрибация (WebSocket)
│       │   ├── data.py        # Данные и транскрипции
│       │   ├── offers.py      # Управление офферами
│       │   ├── content_plan.py # Контент-план
│       │   ├── grammar.py     # Проверка грамматики
│       │   ├── health.py      # Health checks
│       │   └── lightrag.py    # LightRAG proxy
│       ├── services/          # Сервисы
│       │   ├── chunking_service.py
│       │   ├── embedding_service.py
│       │   ├── qdrant_service.py
│       │   ├── llm_service.py
│       │   └── ...
│       ├── models/            # Pydantic модели
│       └── core/              # Конфигурация
├── frontend/                   # React приложение
│   ├── src/
│   │   ├── components/        # React компоненты
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
├── lightrag/                   # LightRAG интеграция
├── qdrant/                     # Qdrant данные
├── static/                     # Frontend build (генерируется)
├── dev.sh                      # 🚀 Скрипт для разработки
├── pyproject.toml              # Poetry конфигурация
├── docker-compose.yml          # Docker Compose
├── Dockerfile                  # Docker образ
└── README.md                   # Документация
```

> **✅ Модульная архитектура:** Проект использует модульную структуру в `backend/app/`

## 🛠 Технологии

- **Python 3.12+**
- **FastAPI** - веб-фреймворк
- **Poetry** - управление зависимостями
- **Qdrant** - векторная база данных
- **Polza.AI** - API для эмбеддингов
- **Tiktoken** - подсчет токенов
- **PyPDF** - извлечение текста из PDF файлов
- **React** - фронтенд фреймворк
- **Vite** - сборщик для React

## 📚 API Endpoints

### Книги (Books API)

#### Загрузка книги
```bash
POST /books/upload
Content-Type: application/json

{
  "title": "Название книги",
  "content": "Текст книги...",
  "metadata": {}
}
```

#### Загрузка книги из файла
```bash
POST /books/upload-file
Content-Type: multipart/form-data

file: <файл>
title: "Название книги" (опционально)
metadata: "{}" (опционально, JSON строка)
```

**Поддерживаемые форматы:**
- PDF файлы (`.pdf`) - автоматическое извлечение текста
- Текстовые файлы (`.txt`, `.md`, `.text`)
- Другие текстовые форматы (попытка декодирования UTF-8)

#### Поиск по книгам
```bash
POST /books/search
Content-Type: application/json

{
  "query": "Ваш поисковый запрос",
  "limit": 10,
  "book_id": "опциональный фильтр по ID книги"
}
```

#### Список коллекций
```bash
GET /books/collections
```

#### Информация о коллекции
```bash
GET /books/collection/{collection_name}
```

#### Удаление коллекции
```bash
DELETE /books/collection/{collection_name}
```

## ⚙️ Конфигурация

Создайте файл `.env` или установите переменные окружения:

```env
# Qdrant
QDRANT_URL=http://qdrant:6333

# Polza.AI
POLZA_AI_API_KEY=your_api_key_here
POLZA_AI_API_URL=https://api.polza.ai/v1
```

## 🐳 Docker

Запуск через Docker Compose:

```bash
docker-compose up -d
```

Сервисы:
- `launches-ui` - основное приложение (порт 8000)
- `lightrag` - LightRAG сервис (порт 9621)
- `qdrant` - Qdrant векторная БД (порт 6333)

## 📝 Лицензия

MIT

