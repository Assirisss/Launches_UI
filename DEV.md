# 🚀 Режим разработки (Dev Mode)

## Быстрый старт

Запустите скрипт для автоматического запуска всех серверов:

```bash
./dev.sh
```

Этот скрипт запустит:
- **Frontend (Vite)** на порту **3000** с hot reload
- **Backend (FastAPI)** на порту **8000** с auto-reload

## Ручной запуск

### Вариант 1: Два терминала

**Терминал 1 - Backend:**
```bash
poetry run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**Терминал 2 - Frontend:**
```bash
cd frontend
npm run dev
```

### Вариант 2: Один терминал (фоновые процессы)

```bash
# Backend в фоне
poetry run uvicorn main:app --host 0.0.0.0 --port 8000 --reload &

# Frontend в фоне
cd frontend && npm run dev &
```

## Порты

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **LightRAG**: http://localhost:9621
- **Qdrant**: http://localhost:6333

## Hot Reload

### Frontend (Vite)
- ✅ Автоматически перезагружает при изменении `.jsx`, `.js`, `.css` файлов
- ✅ Hot Module Replacement (HMR) - обновляет только измененные компоненты
- ✅ Не требует перезагрузки страницы

### Backend (FastAPI)
- ✅ Автоматически перезагружается при изменении `.py` файлов
- ✅ Флаг `--reload` включает auto-reload

## Проксирование

Vite автоматически проксирует запросы:
- `/books/*` → `http://localhost:8000/books/*`
- `/health` → `http://localhost:8000/health`
- `/api/*` → `http://localhost:8000/api/*`
- `/documents/*` → `http://localhost:9621/documents/*`
- `/graphs` → `http://localhost:9621/graphs`
- `/graph/label/*` → `http://localhost:9621/graph/label/*`

## Остановка

Нажмите `Ctrl+C` в терминале, где запущен скрипт `dev.sh`, или остановите процессы вручную.

## Устранение проблем

### Порт 3000 занят
```bash
# Найти процесс на порту 3000
lsof -ti:3000

# Убить процесс
kill -9 $(lsof -ti:3000)
```

### Порт 8000 занят
```bash
# Найти процесс на порту 8000
lsof -ti:8000

# Убить процесс
kill -9 $(lsof -ti:8000)
```

### Изменения не применяются
1. Проверьте, что серверы запущены с флагами `--reload` (backend) и `dev` (frontend)
2. Очистите кеш браузера (Ctrl+Shift+R)
3. Проверьте консоль браузера на ошибки






