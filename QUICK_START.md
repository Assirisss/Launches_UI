# 🚀 Быстрый старт - Запуск на порту 8000

## Объяснение портов

### Режим разработки (DEV):
- **Порт 3000** - Vite dev server (frontend)
  - Запуск: `cd frontend && npm run dev`
  - Hot reload, быстрая разработка
  - Проксирует API запросы к порту 8000

- **Порт 8000** - FastAPI backend
  - Запуск: `poetry run uvicorn main:app --reload`
  - Только API, без фронтенда

### Production режим (всё на 8000):
- **Порт 8000** - FastAPI с фронтендом
  - FastAPI отдает собранный React из папки `static/`
  - Один порт для всего приложения

---

## 📋 Пошаговая инструкция для запуска на 8000

### Шаг 1: Соберите фронтенд
```bash
cd frontend
npm install  # если еще не установлено
npm run build
cd ..
```

### Шаг 2: Скопируйте файлы в static
```bash
rm -rf static/*
cp -r frontend/dist/* static/
```

### Шаг 3: Запустите сервер
```bash
poetry run uvicorn main:app --host 0.0.0.0 --port 8000
```

### Шаг 4: Откройте в браузере
```
http://localhost:8000
```

---

## 🔄 Быстрое обновление (после изменений)

Используйте скрипт:
```bash
./update.sh
```

Или вручную:
```bash
cd frontend && npm run build && cd .. && rm -rf static/* && cp -r frontend/dist/* static/
```

После этого перезапустите сервер (Ctrl+C и снова запустите).

---

## ⚙️ Как это работает

1. **Vite собирает React** → создает `frontend/dist/` с:
   - `index.html`
   - `assets/index-XXX.js` (ваш код)
   - `assets/index-XXX.css` (стили)

2. **Копируем в static/** → FastAPI видит эти файлы

3. **FastAPI отдает:**
   - `/` → `static/index.html` (React приложение)
   - `/static/assets/*` → JS и CSS файлы
   - `/books/*` → API endpoints
   - `/documents/*` → проксируется к LightRAG

4. **Всё работает на одном порту 8000!** 🎉

---

## 🐳 Альтернатива: Docker

Если используете Docker:
```bash
docker-compose up --build -d launches-ui
```

Это автоматически соберет фронтенд и запустит всё на 8000.

