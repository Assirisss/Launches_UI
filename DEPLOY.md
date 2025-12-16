# 🚀 Инструкция по деплою на порт 8000

## Быстрый деплой

### Вариант 1: Локальный деплой (без Docker)

1. **Соберите фронтенд:**
```bash
cd frontend
npm install
npm run build
cd ..
```

2. **Скопируйте собранные файлы в static:**
```bash
# Убедитесь, что директория static существует
mkdir -p static

# Скопируйте собранные файлы
cp -r frontend/dist/* static/
```

3. **Запустите FastAPI сервер:**
```bash
poetry run uvicorn main:app --host 0.0.0.0 --port 8000
```

Приложение будет доступно на `http://localhost:8000`

### Вариант 2: Docker Compose (рекомендуется)

1. **Соберите и запустите все сервисы:**
```bash
docker-compose up --build -d
```

2. **Проверьте статус:**
```bash
docker-compose ps
```

3. **Просмотр логов:**
```bash
docker-compose logs -f launches-ui
```

Приложение будет доступно на `http://localhost:8000`

## Что происходит при деплое

1. **Frontend сборка:**
   - Vite собирает React приложение в `frontend/dist/`
   - Все статические файлы (JS, CSS, assets) попадают в `dist/`
   - `index.html` также в `dist/`

2. **Backend сервер:**
   - FastAPI монтирует директорию `static/` на `/static`
   - `index.html` отдается из корня (`/`)
   - Все API endpoints работают на том же порту 8000

3. **API маршруты:**
   - `/books/*` - API для работы с книгами в Qdrant
   - `/documents/*` - проксируется к LightRAG (порт 9621)
   - `/graphs` - проксируется к LightRAG для графа знаний
   - `/` - React приложение (SPA)

## Переменные окружения

Создайте файл `.env` в корне проекта:

```env
# Qdrant
QDRANT_URL=http://qdrant:6333

# LightRAG
LIGHTRAG_URL=http://lightrag:9621

# Polza.AI (для эмбеддингов)
POLZA_AI_API_KEY=your_api_key_here
POLZA_AI_API_URL=https://api.polza.ai/v1

# Порты (опционально)
LAUNCHES_UI_PORT=8000
LIGHTRAG_PORT=9621
QDRANT_PORT=6333
```

## Проверка работы

1. Откройте `http://localhost:8000` в браузере
2. Проверьте вкладки:
   - 📚 Библиотека - загрузка книг в Qdrant
   - 📄 Документы (LightRAG) - загрузка в LightRAG
   - 🕸️ Граф знаний - визуализация графа

3. Проверьте API:
```bash
curl http://localhost:8000/health
curl http://localhost:8000/books/list
```

## Обновление после изменений

Если вы внесли изменения во фронтенд:

```bash
cd frontend
npm run build
cd ..
cp -r frontend/dist/* static/
# Перезапустите сервер
```

Если используете Docker:
```bash
docker-compose up --build -d launches-ui
```

## Troubleshooting

### Фронтенд не загружается
- Проверьте, что `static/index.html` существует
- Проверьте, что `static/assets/` содержит JS и CSS файлы
- Проверьте консоль браузера на ошибки

### API не работает
- Проверьте, что backend запущен: `curl http://localhost:8000/health`
- Проверьте логи: `docker-compose logs launches-ui`

### Граф не отображается
- Проверьте, что LightRAG запущен: `curl http://localhost:9621/health`
- Проверьте, что Qdrant доступен: `curl http://localhost:6333/collections`

