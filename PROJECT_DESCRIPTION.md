# Launches UI — Подробное описание проекта

> **Назначение**: Полнофункциональная SaaS-платформа для продюсеров запусков и экспертов. Объединяет AI-анализ экспертов, генерацию контента, управление базой знаний (RAG), Telegram-интеграцию и CRM-инструменты.
> **Язык интерфейса**: Русский
> **Статус**: Production-ready, задеплоен на `tolmach.work`

---

## Технологический стек

### Backend
| Компонент | Технология | Версия |
|---|---|---|
| Язык | Python | 3.12 |
| Web-фреймворк | FastAPI | ^0.115.0 |
| ASGI-сервер | Uvicorn | ^0.32.0 |
| Валидация данных | Pydantic | v2 |
| БД-драйвер | asyncpg (без ORM) | ^0.29.0 |
| Векторная БД | Qdrant | ^1.7.0 |
| Telegram-парсинг | Telethon | ^1.42.0 |
| Telegram-боты | aiogram | 3.x |
| JWT | python-jose | ^3.3.0 |
| Пароли | passlib[bcrypt] | ^1.7.4 |
| Retry-логика | tenacity | ^8.2.3 |
| PDF | pypdf | ^6.4.0 |
| Word | python-docx | ^1.1.0 |
| Шифрование | cryptography (Fernet) | ^42.0.0 |
| Email | resend | ^0.8.0 |
| Docker SDK | docker | ^7.0.0 |
| Сборщик | Poetry | — |

### Frontend
| Компонент | Технология | Версия |
|---|---|---|
| Фреймворк | React | 18.3.1 |
| Сборщик | Vite | 5.4.2 |
| Роутинг | React Router DOM | v6 |
| HTTP-клиент | Axios | ^1.7.7 |
| Графики | Recharts | ^3.6.0 |
| Граф-визуализация | @react-sigma + graphology | — |
| Node-диаграммы | @xyflow/react | ^12.0.0 |
| PDF-экспорт | jsPDF | ^4.1.0 |
| Тесты | Vitest + Testing Library | — |

### Базы данных и хранилища
| Назначение | Технология |
|---|---|
| Основная БД | PostgreSQL 16 |
| Векторная БД | Qdrant (4 коллекции, 3072 dim) |
| Граф-RAG | LightRAG (отдельный Docker-сервис) |
| Файловое хранилище | Локальная ФС (`materials/`, `telegram_sessions/`) |

### Внешние API
| Назначение | Провайдер |
|---|---|
| LLM (генерация текста) | DeepSeek (`deepseek-chat`) |
| Эмбеддинги | Polza.AI (`text-embedding-3-large`, 3072 dim) |
| Транскрипция | RunPod (serverless Whisper) |
| Email (верификация) | Resend |
| Telegram-парсинг | Telethon (Telegram MTProto API) |
| Telegram-боты | aiogram 3 (Telegram Bot API) |

### Инфраструктура
| Компонент | Технология |
|---|---|
| Контейнеризация | Docker + Docker Compose |
| Реверс-прокси | Nginx (Alpine) |
| SSL | Let's Encrypt (certbot, auto-renewal) |
| Домен | `tolmach.work` |

---

## Архитектура системы

```
┌─────────────────────────────────────────────────────┐
│                    Internet                          │
└───────────────────────┬─────────────────────────────┘
                        │ 80/443
             ┌──────────▼──────────┐
             │   Nginx + certbot   │  ← SSL, реверс-прокси
             └──────────┬──────────┘
                        │ :8000
          ┌─────────────▼─────────────┐
          │    launches-ui (FastAPI)   │
          │  28 роутеров + React SPA   │
          └──────┬──────┬──────┬───────┘
                 │      │      │
         :5432   │ :6333│ :9621│ :8001
    ┌────▼────┐ ┌▼────┐ ┌▼────┐ ┌▼──────────────┐
    │Postgres │ │Qdrant│ │Light│ │telegram-worker│
    │   16    │ │(vec.)│ │RAG  │ │(aiogram 3)    │
    └─────────┘ └─────┘ └─────┘ └───────────────┘
```

**Telegram Bot Worker** — отдельный сервис:
- Единый polling-цикл для всех ботов (aiogram 3)
- Авто-синхронизация конфигурации из основной БД каждые 10 секунд
- 5 попыток перезапуска с экспоненциальным backoff (5s → 60s)
- Recovery loop каждые 5 минут при полном отказе
- Управление через REST API на порту 8001 (`X-Worker-Secret` auth)

**LightRAG** — отдельный сервис (порт 9621):
- Граф-RAG с извлечением сущностей и отношений
- Изоляция по заголовку `LIGHTRAG-WORKSPACE: {user_id}`
- Векторное хранилище: Qdrant
- LLM: DeepSeek, Embeddings: Polza.AI

---

## Аутентификация и роли

### Роли пользователей

| Роль | Возможности |
|---|---|
| `user` | Базовый доступ — эксперты, генерация, библиотека |
| `pro` | + Авто-поиск Telegram-каналов |
| `admin` | + Системные промпты, назначение ролей |
| `super_admin` | Полный доступ, Рабочее пространство |

> **Первый зарегистрированный пользователь автоматически получает роль `admin`.**

### Поток аутентификации

```
POST /auth/register
  → 6-значный код верификации → Resend API (email)

POST /auth/verify-email
  → JWT-токен (HS256, 30 дней)
  → Инициализация LightRAG workspace для пользователя

POST /auth/login
  → bcrypt-проверка + rate limiting (счётчик неудач)
  → JWT-токен

Все защищённые маршруты → Authorization: Bearer <token>
```

**Восстановление пароля**: forgot-password → код на email → verify → reset

**Frontend**: JWT в `localStorage`, axios-interceptor автоматически добавляет Bearer token. 401 → редирект на `/login` (кроме `/graph`, `/lightrag`, `/tools` — гостевой режим).

---

## Модуль: Эксперты

Центральный модуль. Эксперт — человек (блогер, спикер), чьи контент и стиль анализируются для создания материалов.

### Поля эксперта

| Поле | Тип | Описание |
|---|---|---|
| `name` | string | Имя |
| `description` | text | Описание |
| `telegram` | string | Username канала |
| `youtube` | string | URL канала |
| `niche` | string | Ниша / тематика |
| `priority` | enum | Низкий / Средний / Высокий |
| `folder_id` | FK | Папка организации |
| `telegram_posts` | JSONB | Спаршенные посты (до 50 шт.) |
| `analysis` | JSONB | AI-анализ: profile, products, strengths, style, context |
| `last_offer_*` | text/timestamp | Последний оффер |

### Функциональность

**Управление:**
- CRUD экспертов, организация по цветным папкам
- Drag-and-drop между папками
- Сортировка по приоритету, фильтрация по нишам
- Bulk-выбор (режим выбора нескольких)
- Inline-редактирование всех полей (click-to-edit, auto-save при blur)

**Парсинг Telegram:**
```
POST /experts/{id}/parse-telegram
→ Telethon → посты за 6 месяцев → топ-50 по вовлечённости
→ Сохраняет в experts.telegram_posts (JSONB)
```

**AI-анализ:**
```
POST /experts/{id}/analyze
→ telegram_posts + системный промпт → DeepSeek LLM
→ Сохраняет в experts.analysis:
   profile / products / strengths / style / context
```

**API:**
```
GET/POST/PUT/DELETE /api/v1/experts/{id}
POST /api/v1/experts/{id}/parse-telegram
POST /api/v1/experts/{id}/analyze
PUT  /api/v1/experts/{id}/telegram-posts
PUT  /api/v1/experts/{id}/analysis
PUT  /api/v1/experts/{id}/offer

GET/POST/PUT/DELETE /api/v1/folders/{id}
PUT /api/v1/experts/{id}/folder

GET/POST/PUT/DELETE /api/v1/groups/{id}
```

---

## Модуль: Генерация контента

### Генератор постов (PostWriter)

AI-генерация Telegram-постов.

**Алгоритм:**
```
1. Vector-поиск в books_posts (Qdrant) — если включено
2. Запрос в LightRAG (граф знаний) — если включено
3. Объединение контекста (LightRAG приоритетнее)
4. Формирование промпта + brand_dna (если выбран бренд-войс)
5. DeepSeek LLM → пост
```

**Настройки (сохраняются per-user):** системный промпт, шаблон, бренд-войс, использование книг/графа, режим кастомных промптов.

**API:**
```
POST /api/v1/posts/generate    — генерация (квота: llm)
POST /api/v1/posts/regenerate  — регенерация с обратной связью
```

### Обработчик возражений (ObjectionHandler)

AI-ответы на возражения на основе загруженных книг.

```
Возражение → vector-поиск в books_objections → контекст → DeepSeek LLM → ответ
```

**API:**
```
POST /api/v1/objections/handle
GET  /api/v1/objections/list
POST /api/v1/objections/upload-file
```

### Проверка грамматики

```
POST /api/v1/grammar/check
```

---

## Модуль: База знаний (RAG + LightRAG)

### Векторная библиотека (Qdrant)

Три отдельные коллекции:

| Коллекция | Назначение |
|---|---|
| `books_posts` | Для генерации постов |
| `books_objections` | Для ответов на возражения |
| `books_offers` | Для генерации офферов |
| `transcriptions` | Результаты транскрипций |

**Параметры:** 3072 dim, Cosine, модель `text-embedding-3-large` (Polza.AI), чанки 1024 токена / overlap 50.

**Форматы:** PDF, TXT, RTF, DOCX

**API:**
```
POST   /api/v1/books/upload        — загрузить текст
POST   /api/v1/books/upload-file   — загрузить файл
POST   /api/v1/books/search        — vector-поиск
GET    /api/v1/books/list          — список книг с количеством чанков
DELETE /api/v1/books/{id}         — удалить книгу со всеми чанками
```

### Граф знаний (LightRAG)

Продвинутый RAG: извлечение сущностей и отношений из документов → граф знаний.

**Изоляция:** `LIGHTRAG-WORKSPACE: {user_id}` header в каждом запросе.

**Возможности:**
- Загрузка документов → автоматическое построение графа (DeepSeek)
- Визуализация графа (Force Atlas 2, drag-and-drop узлов, цветовое кодирование типов)
- Поиск по лейблам/сущностям
- Использование при генерации постов

**API (proxy через основной backend):**
```
POST   /api/v1/lightrag/documents/upload
POST   /api/v1/lightrag/documents/paginated
DELETE /api/v1/lightrag/documents/delete_document
GET    /api/v1/lightrag/graphs
GET    /api/v1/lightrag/graph/label/list
GET    /api/v1/lightrag/graph/label/search
```

---

## Модуль: Telegram-интеграция

### 1. Парсинг каналов (Telethon)

- Per-user Telethon сессии: `telegram_sessions/telegram_session_{user_id}`
- Авторизация: номер телефона → код → опционально 2FA
- Парсинг: последние 6 месяцев, топ-50 постов по вовлечённости

**API:**
```
GET    /api/v1/telegram-auth/status
POST   /api/v1/telegram-auth/start    — запросить код
POST   /api/v1/telegram-auth/verify   — создать сессию
DELETE /api/v1/telegram-auth/logout
```

### 2. Survey-боты (aiogram 3 + telegram-worker)

Создание опросных ботов с управляемыми вопросами и сбором ответов.

**Конфигурация бота:**
- Telegram Bot Token (зашифрован Fernet)
- Приветственное сообщение
- Сообщение при завершении / "уже прошёл"
- Медиа по завершении (файл/изображение из materials, до 50 МБ)

**Вопросы:** CRUD, сортировка, варианты ответов (кнопки) или свободный текст.

**Ответы:**
- Просмотр с пагинацией
- Статистика и распределение по вариантам (charts)
- Экспорт в CSV
- Массовое удаление

**API:**
```
POST/GET/PUT/DELETE /api/v1/telegram-bot/{id}
POST /api/v1/telegram-bot/{id}/start
POST /api/v1/telegram-bot/{id}/stop
POST/PUT/DELETE /api/v1/telegram-bot/{id}/questions/{qid}
PUT  /api/v1/telegram-bot/{id}/questions/reorder
GET  /api/v1/telegram-bot/{id}/responses
GET  /api/v1/telegram-bot/responses/export   — CSV
```

**Воркер (внутренний control API, порт 8001):**
```
POST   /worker/bots/{id}   — добавить/обновить бота
DELETE /worker/bots/{id}   — удалить
GET    /worker/health       — статус polling
POST   /worker/bots/sync   — принудительная синхронизация
```

---

## Модуль: Аудитория

Управление базой подписчиков + анкетирование + AI-анализ.

**Возможности:**
- CRUD подписчиков (имя, контакт, заметки)
- Конструктор шаблона анкеты с произвольными вопросами
- Заполнение ответов per-подписчик (полноэкранный режим)
- AI-отчёт по всей аудитории (DeepSeek)

**API:**
```
GET/POST/PUT/DELETE /api/v1/audience/subscribers/{id}
GET/POST            /api/v1/audience/template
GET/POST            /api/v1/audience/subscribers/{id}/answers
POST                /api/v1/audience/analyze
```

---

## Модуль: Контент-план

Календарь публикаций с иерархией постов.

**Возможности:**
- CRUD постов: заголовок, текст, дата публикации
- `parent_post_id` — цепочки связанных постов
- Месячный календарь + недельный вид
- Drag-and-drop для смены даты
- Статистика: всего / на неделе / предстоящие / прошедшие

**API:**
```
GET/POST            /api/v1/content-plan/posts
GET/PUT/DELETE      /api/v1/content-plan/posts/{id}
```

---

## Модуль: Оффер

AI-генерация и архив продающих предложений.

**Алгоритм генерации:**
```
Vector-поиск в books_offers → контекст + системный промпт → DeepSeek LLM → оффер
```

**Возможности:** список офферов, генерация, регенерация с обратной связью, ручное добавление/редактирование, загрузка PDF/TXT в базу.

**API:**
```
GET/POST/PUT/DELETE /api/v1/offers/{id}
POST   /api/v1/offers/generate
POST   /api/v1/offers/regenerate
GET    /api/v1/offers/list
POST   /api/v1/offers/upload-file
```

---

## Модуль: Воронка (CRM)

Отслеживание контактов по этапам продаж.

**Поля контакта:** имя, контакт, Telegram, стадия (lead/purchase), сумма покупки, заметки.

**Возможности:**
- CRUD контактов
- Конвертация лида в покупку с суммой
- Откат к стадии лида
- Статистика: конверсия, выручка
- Графики и метрики (компонент Economics)

**API:**
```
GET/POST/PUT/DELETE /api/v1/funnel/contacts/{id}
POST   /api/v1/funnel/contacts/{id}/purchase
POST   /api/v1/funnel/contacts/{id}/revert
GET    /api/v1/funnel/stats
```

---

## Модуль: Транскрипция медиа

Преобразование аудио/видео в текст через RunPod (serverless Whisper) с реал-тайм прогрессом.

**Поддерживаемые форматы:** MP4, AVI, MOV, MP3, WAV, M4A и другие.

**4 стадии обработки:**
```
STAGE_0: Извлечение аудио из видео (ffmpeg)
STAGE_1: Нарезка на чанки < 9 МБ
STAGE_2: Параллельная транскрипция через RunPod Whisper
STAGE_3: Объединение → сохранение в Qdrant (коллекция transcriptions)
```

**Взаимодействие:**
```
POST /api/v1/transcription/start → { task_id, websocket_url }
WS   /api/v1/transcription/ws/{task_id}
  → { type: "progress", stage: "STAGE_2", progress_percent: 65 }
  → { type: "completed", result: { text: "..." } }
```

**RunPod cold-start:** авто-детекция CUDA-ошибок, до 2 retry, fallback на модель "small".

---

## Модуль: Бренд-войс

Профили стиля коммуникации для использования в генерации.

**Возможности:**
- Анализ постов → AI выделяет `brand_dna` (JSON-описание стиля)
- Редактирование профиля вручную
- Подключение к генератору постов и офферов → стиль текста адаптируется

**API:**
```
GET    /api/v1/brand-voice
POST   /api/v1/brand-voice/analyze   — создать из постов
PUT    /api/v1/brand-voice/{id}
DELETE /api/v1/brand-voice/{id}
```

---

## Модуль: Авто-поиск каналов

Автоматический поиск похожих Telegram-каналов. **Доступ:** роль `pro`, `admin`, `super_admin`.

**Возможности:**
- Добавление каналов вручную
- Сканирование: параметры (лимит, мин/макс подписчиков, папка)
- WebSocket: реал-тайм прогресс сканирования
- Цветные папки с right-click контекстным меню
- Поиск/фильтрация каналов по имени
- Отправка канала в список экспертов
- Статусы: unscanned / scanning / scanned

**API:**
```
GET/POST/DELETE /api/v1/auto-search/channels/{id}
POST            /api/v1/auto-search/scan
POST            /api/v1/auto-search/scan/start   — WebSocket

GET/POST/PUT/DELETE /api/v1/auto-search/folders/{id}
```

---

## Модуль: Рабочее пространство

**Доступ:** `super_admin`. Агрегированный дашборд.

**Вложенные разделы:**
- **WeeklyCalendar** — недельный календарь
- **TodoList** — задачи (CRUD, toggle, приоритеты)
- **ContentPlan** — контент-план
- **AudienceAnalysis** — аудитория
- **PostWriter** — генератор постов
- **Economics** — воронка + финансовые метрики

**Дашборд:** параллельная загрузка статистики всех модулей, cards с метриками.

**API Todo:**
```
GET/POST/PUT/DELETE /api/v1/todos/{id}
PATCH /api/v1/todos/{id}/toggle
```

---

## Модуль: Инструменты

### Video Unpacker
- Загрузка видео → извлечение сцен, метаданных, AI-анализ структуры
- `POST /api/v1/video-unpack/upload`

### Транскрибер (Audio/Video)
- Unified UI для аудио и видео
- Прогресс через WebSocket

### Извлечение текста
- `POST /api/v1/extract/text` — PDF/TXT/DOCX/RTF → текст (с OCR)
- `POST /api/v1/extract/structured` — извлечение таблиц и структур

### Грамматика
- AI-проверка и исправление текста

---

## Администрирование

### Системные промпты (admin/super_admin)

Настройка промптов для трёх блоков: `offer`, `post_writer`, `objection_handler`.
Поддержка group-specific промптов (для группы пользователей) + глобальный fallback.

### Управление ролями

```
POST /api/v1/admin/assign-admin   — назначить admin (super_admin)
POST /api/v1/admin/assign-pro     — назначить pro (admin+)
POST /api/v1/admin/change-role    — изменить любую роль (super_admin)
```

### Файловые материалы (Materials)

Файловое хранилище для Telegram-ботов (изображения, документы).
- Путь: `materials/{user_id}/{material_id}_{safe_filename}`
- Санитизация: только `[a-zA-Z0-9._- ]`
- Лимит передачи в Telegram: 50 МБ

### Квоты и статистика использования

| Тип квоты | Что считается |
|---|---|
| `llm` | Генерация постов, офферов, обработка возражений |
| `transcription` | Запуски транскрипции |

- Per-user daily + monthly limits
- Super admin — квоты не применяются
- Превышение → HTTP 429

**API:**
```
GET  /api/v1/usage/stats                         — статистика пользователя
GET  /api/v1/usage/admin/users                   — все пользователи (admin)
POST /api/v1/usage/admin/limits                  — установить лимиты
DELETE /api/v1/usage/admin/limits/{uid}/{type}  — сбросить лимиты
```

### Группы пользователей

- Создание группы с уникальным invite-кодом
- Вступление по коду
- Управление участниками: просмотр, удаление
- Регенерация кода
- Group-specific системные промпты

---

## Инфраструктура и деплой

### Docker-сервисы (Production)

| Сервис | Образ | Порты | Назначение |
|---|---|---|---|
| `launches-ui` | Custom | 8000 (internal) | FastAPI + React SPA |
| `telegram-worker` | Custom | 8001 (internal) | Telegram bot polling |
| `postgres` | postgres:16-alpine | 5432 (internal) | Основная БД |
| `qdrant` | qdrant/qdrant:latest | 6333 (internal) | Векторная БД |
| `lightrag` | Custom (multi-stage) | 9621 (internal) | Граф-RAG |
| `nginx` | nginx:alpine | **80, 443 (public)** | Реверс-прокси + SSL |
| `certbot` | certbot/certbot | — | Auto-renewal SSL |

Все сервисы на внутренней bridge-сети. Наружу открыт только nginx.

### Nginx

- HTTP → HTTPS редирект (301)
- SSL: Let's Encrypt, auto-renewal каждые 12 часов
- Security headers: HSTS (1 год), X-Frame-Options, X-XSS-Protection, X-Content-Type-Options
- WebSocket: `Upgrade` + `Connection: upgrade`
- Таймауты: 300 секунд (для длинных LLM-запросов)
- Max upload: 500 МБ

### Health Checks

```
launches-ui:     curl http://localhost:8000/health   (40s startup period)
telegram-worker: curl http://localhost:8001/worker/health
postgres:        pg_isready
qdrant:          TCP 6333
```

### Shared Volumes

```
postgres_data          — данные PostgreSQL (persistent)
./qdrant/data          — векторные данные Qdrant (persistent)
./lightrag/data        — граф LightRAG (persistent)
./materials            — файлы пользователей (shared: ui ↔ worker)
./telegram_sessions    — Telethon-сессии per-user
/etc/letsencrypt       — SSL-сертификаты
```

### LightRAG Dockerfile (multi-stage)

1. Node 20 — сборка WebUI
2. Python 3.12 + Rust + uv — сборка зависимостей
3. Python 3.12-slim — финальный образ с pre-populated tiktoken cache

---

## База данных (PostgreSQL 16)

**Паттерн:** Raw asyncpg, без ORM. Shared connection pool (1–10 соединений). Таблицы создаются автоматически при старте.

### Таблицы

**Пользователи и auth:**
`users`, `user_settings`, `email_verification_codes`, `password_reset_codes`, `login_attempts`, `system_prompts`

**Эксперты и контент:**
`experts` (+ JSONB: telegram_posts, analysis), `folders`, `groups`, `content_plan_posts`, `offers`, `materials`, `brand_voice`, `workspace_todos`

**Telegram-боты:**
`telegram_bots` (encrypted tokens), `bot_questions`, `bot_question_options`, `bot_responses`

**Аудитория:**
`audience_subscribers`, `audience_questionnaire_template`, `audience_answers`

**Авто-поиск:**
`auto_search_channels`, `auto_search_folders`

**Квоты и CRM:**
`api_usage`, `usage_limits`, `funnel_contacts`

**Паттерн мультитенантности:** каждая таблица имеет `user_id` + `ON DELETE CASCADE` к `users`.

### Qdrant (Vector DB)

| Коллекция | Dim | Distance |
|---|---|---|
| `books_posts` | 3072 | Cosine |
| `books_objections` | 3072 | Cosine |
| `books_offers` | 3072 | Cosine |
| `transcriptions` | 3072 | Cosine |

---

## Внешние интеграции

### DeepSeek LLM
- OpenAI-compatible API, модель `deepseek-chat`
- Глобальный ключ из `DEEPSEEK_API_KEY`
- Retry: 3 попытки, экспоненциальный backoff
- Используется: посты, офферы, возражения, анализ экспертов, анализ аудитории, LightRAG

### Polza.AI (Embeddings)
- Модель `text-embedding-3-large`, 3072 dim
- Глобальный ключ из `POLZA_AI_API_KEY`
- Используется: все 4 коллекции Qdrant + LightRAG

### RunPod (Serverless Whisper)
- Serverless GPU транскрипция
- Poll-based: create job → poll status → result
- Cold-start handling: auto-retry x2, fallback на модель "small"

### Resend (Email)
- Транзакционные письма: верификация email, сброс пароля
- Ключ из `RESEND_API_KEY`, отправитель из `EMAIL_FROM`

### Telegram MTProto API (Telethon)
- Per-user сессии, глобальные `TELEGRAM_API_ID` / `TELEGRAM_API_HASH`
- Парсинг: 6 месяцев истории, топ-50 по вовлечённости

### Telegram Bot API (aiogram 3)
- Per-bot токены, зашифрованы Fernet
- Воркер: отдельный сервис, синхронизация из БД каждые 10с

---

## Мультитенантность и безопасность

| Уровень | Механизм |
|---|---|
| PostgreSQL | `user_id` в каждой таблице + WHERE во всех запросах |
| Qdrant | `user_id` в payload + Filter при поиске |
| LightRAG | `LIGHTRAG-WORKSPACE: {user_id}` header → ContextVar изоляция |
| Файловая система | `materials/{user_id}/`, `telegram_sessions/telegram_session_{user_id}` |

**Безопасность:**
- JWT: HS256, 30 дней, `openssl rand -hex 32`
- Пароли: bcrypt, salt per-password
- Токены ботов: Fernet-шифрование
- Межсервисная auth: `X-Worker-Secret` header
- Rate limiting: счётчик неудач per-email + per-IP
- CORS: configurable origins
- SSL: Let's Encrypt, HSTS 1 год, `server_tokens off`
- Docker: только nginx открыт наружу
- Имена файлов: санитизация `[a-zA-Z0-9._- ]`

---

## Переменные окружения (полный список)

```bash
# PostgreSQL
POSTGRES_HOST / PORT / USER / PASSWORD / DB

# JWT
JWT_SECRET                  # openssl rand -hex 32
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=43200

# LLM
DEEPSEEK_API_KEY
DEEPSEEK_API_URL=https://api.deepseek.com

# Embeddings
POLZA_AI_API_KEY

# Telegram
TELEGRAM_API_ID
TELEGRAM_API_HASH

# Vector DB
QDRANT_URL=http://qdrant:6333

# RAG
LIGHTRAG_URL=http://lightrag:9621

# CORS
CORS_ORIGINS=https://yourdomain.com

# Email
RESEND_API_KEY
EMAIL_FROM=verify@yourdomain.com
EMAIL_FROM_NAME=Launches UI

# Transcription
RUNPOD_API_KEY
RUNPOD_ENDPOINT_ID

# Security
BOT_TOKEN_ENCRYPTION_KEY    # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
WORKER_AUTH_SECRET          # openssl rand -hex 32

# Optional
TELEGRAM_WORKER_URL=http://telegram-worker:8001
MATERIALS_DIR=materials
TELEGRAM_SESSIONS_DIR=telegram_sessions
DATABASE_SYNC_INTERVAL=10
```

---

## Итоговая структура API (28 роутеров, ~150+ эндпоинтов)

```
/api/v1/auth/*           — аутентификация, верификация, сброс пароля
/api/v1/admin/*          — системные промпты, управление ролями
/api/v1/settings/*       — настройки пользователя (key-value)
/api/v1/experts/*        — CRUD экспертов, парсинг, AI-анализ
/api/v1/folders/*        — папки экспертов
/api/v1/groups/*         — группы пользователей
/api/v1/posts/*          — генерация постов (AI)
/api/v1/offers/*         — генерация и архив офферов
/api/v1/objections/*     — обработка возражений
/api/v1/books/*          — библиотека документов (Qdrant)
/api/v1/lightrag/*       — граф знаний (proxy к LightRAG)
/api/v1/brand-voice/*    — бренд-профили
/api/v1/content-plan/*   — контент-план
/api/v1/materials/*      — файловые материалы
/api/v1/telegram-auth/*  — авторизация Telegram (Telethon)
/api/v1/telegram-bot/*   — управление survey-ботами
/api/v1/audience/*       — аудитория + анкетирование
/api/v1/auto-search/*    — авто-поиск Telegram-каналов
/api/v1/funnel/*         — CRM-воронка
/api/v1/transcription/*  — транскрипция (REST + WebSocket)
/api/v1/video-unpack/*   — распаковка видео
/api/v1/extract/*        — извлечение текста
/api/v1/grammar/*        — грамматика
/api/v1/todos/*          — задачи
/api/v1/usage/*          — квоты и статистика
/api/v1/data/*           — экспорт/импорт данных
/api/v1/health           — health check
```

---

*Документ составлен на основе полного анализа кодовой базы. Актуален на март 2026.*
