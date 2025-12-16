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
├── main.py            # FastAPI приложение
├── models/            # Модели данных
│   └── document.py    # Модели для документов и чанков
├── services/          # Сервисы
│   ├── chunking_service.py    # Разбиение текста на чанки
│   ├── embedding_service.py   # Векторизация через Polza.AI
│   └── qdrant_service.py      # Работа с Qdrant
├── frontend/          # React приложение
│   ├── src/
│   │   ├── components/
│   │   │   └── BookUploader.jsx  # Компонент загрузки книг
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
├── static/            # Собранные статические файлы (генерируется)
├── pyproject.toml     # Конфигурация Poetry
├── docker-compose.yml  # Docker Compose конфигурация
├── Dockerfile         # Docker образ
└── README.md          # Документация
```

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

