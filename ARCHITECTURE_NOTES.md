# Заметки об архитектуре проекта

## История изменений

### 2025-12-27: Успешная миграция на модульную архитектуру ✅

Миграция выполнена успешно по 8-фазному плану.

**Что было сделано:**
- Phase 1: Создан `backend/app/routers/books.py` (10 endpoints)
- Phase 2: Наполнен `backend/app/routers/posts.py` (2 endpoints)
- Phase 3: Добавлены transcription storage endpoints в `data.py` (3 endpoints)
- Phase 4: Улучшен `health.py` (PostgreSQL check, /lightrag/status)
- Phase 5: Добавлены static files mounting и SPA fallback в `main.py`
- Phase 6: Мигрированы сервисы в `backend/app/services/`
- Phase 7: Переключена точка входа на `backend.app.main:app`
- Phase 8: Cleanup старых файлов (TODO)

**Текущая архитектура:**
- Точка входа: `backend.app.main:app`
- dev.sh использует: `uvicorn backend.app.main:app`
- Dockerfile использует: `uvicorn backend.app.main:app`

**Все endpoints теперь в модульной структуре!**

---

### 2025-12-27: Первая попытка миграции (ОТКАЧЕНА)

#### Что пытались сделать
Попытались переключить проект с монолитного `main.py` на модульную структуру `backend/app/main.py`, чтобы:
- Разделить код по роутерам (отдельные файлы для каждого API)
- Упростить поддержку
- Сократить размер главного файла

#### Почему откатили
При проверке обнаружили, что **критический функционал был потерян**:

**Потеряно 10+ endpoints Books API**:
- `POST /books/upload` - загрузка книги из текста
- `POST /books/upload-file` - загрузка книги из файла
- `POST /books/search` - поиск по всем книгам
- `GET /books/collections` - список коллекций
- `GET /books/collection/{name}` - информация о коллекции
- `GET /books/list` - список всех книг
- `GET /books/test` - тестовый endpoint
- `GET /books/qdrant-status` - статус Qdrant
- `DELETE /books/collection/{name}` - удалить коллекцию
- `DELETE /books/{book_id}` - удалить книгу

**Также потеряно**:
- LightRAG WebUI (`/webui/*`, `/documents/*`, `/graphs/*`)
- Старые endpoints транскрипций (`/api/v1/transcriptions/*`)
- Главная страница (`/`) и catch-all для frontend

#### Что осталось в модульной структуре
Модульные роутеры (`backend/app/routers/`) содержат только:
- Experts API
- Posts API
- Content Plan API
- Offers API (со своими books для offers)
- Objections API (со своими books для objections)
- Grammar API
- Transcription WebSocket API

**ВАЖНО**: Offers и Objections имеют СВОИ `/upload-file` и `/books/{id}` endpoints, но это НЕ общая библиотека книг!

---

## Текущая архитектура (после отката)

### Главный файл: `main.py` (монолитный, ~2400 строк)

```
/app/
├── main.py               ← ГЛАВНЫЙ ФАЙЛ (используется Docker и dev.sh)
├── backend/
│   └── app/
│       ├── main.py       ← Модульная версия (НЕ используется, но содержит новые роутеры)
│       ├── routers/      ← Новые роутеры (импортируются в main.py)
│       ├── services/
│       ├── models/
│       └── core/
├── services/             ← Старые сервисы (используются в main.py)
├── models/               ← Старые модели (используются в main.py)
└── frontend/
```

### Как работает
- Docker запускает: `uvicorn main:app`
- dev.sh запускает: `uvicorn main:app`
- `main.py` содержит:
  - ✅ Все `/books/*` endpoints (встроенные)
  - ✅ LightRAG proxy endpoints
  - ✅ Старые transcription endpoints
  - ✅ WebUI endpoints
  - ✅ Импорты роутеров из `backend/app/routers/`:
    - experts_router
    - offers_router
    - objections_router
    - content_plan_router
    - transcription_router (новый WebSocket)
    - grammar_router

### Двойная структура
Проект **ГИБРИДНЫЙ**:
- Старые endpoints - в `main.py`
- Новые модули (experts, offers, objections, etc) - в `backend/app/routers/`

---

## План на будущее

### Вариант 1: Постепенная миграция (РЕКОМЕНДУЕТСЯ)

1. **Создать `/backend/app/routers/books.py`**
   - Перенести все `/books/*` endpoints из `main.py`
   - Сохранить всю логику работы с Qdrant
   - Добавить импорт в `main.py`:
     ```python
     from backend.app.routers.books import router as books_router
     app.include_router(books_router)
     ```

2. **Создать `/backend/app/routers/lightrag_webui.py`**
   - Перенести `/webui/*`, `/documents/*`, `/graphs/*` endpoints

3. **Объединить transcription endpoints**
   - Старые `/api/v1/transcriptions/*` перенести в `backend/app/routers/transcription.py`
   - Оставить только WebSocket версию

4. **Создать frontend router**
   - Перенести `GET /` и `GET /{full_path:path}` для статики

5. **Когда всё перенесено**
   - `main.py` станет просто точкой входа (импорты + регистрация роутеров)
   - Можно будет переключиться на `backend.app.main:app`

### Вариант 2: Оставить как есть

Если функционал работает - не трогать. Монолитный `main.py` не идеален, но работает.

---

## Важные правила

### ✅ Где добавлять НОВЫЕ роутеры

**Для новых модулей**:
1. Создай файл: `/backend/app/routers/your_feature.py`
2. Добавь импорт в `main.py`:
   ```python
   from backend.app.routers.your_feature import router as your_feature_router
   ```
3. Зарегистрируй:
   ```python
   app.include_router(your_feature_router, prefix="/api/v1")
   ```

### ❌ НЕ редактируй модульный main.py

Файл `/backend/app/main.py` сейчас **НЕ ИСПОЛЬЗУЕТСЯ**.
Все изменения делай в корневом `/app/main.py`!

---

## Уроки

1. **Всегда проверяй, что весь функционал сохранен** при рефакторинге
2. **Сравнивай списки endpoints** до и после изменений
3. **Тестируй критичные функции** перед деплоем
4. **Держи старую версию** (main.legacy.py) при больших изменениях

---

## Контакты

При вопросах см. git history или этот файл.
