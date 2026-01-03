# Интеграция аккаунтов с LightRAG

## Обзор

Реализована поддержка multi-tenancy (разделения данных по аккаунтам) в LightRAG через механизм workspace.

## Архитектура

### 1. Backend → LightRAG Communication

**Backend Router** (`backend/app/routers/lightrag.py`):
- Извлекает текущего пользователя через JWT токен
- Добавляет `X-Workspace` header с `user_id` в каждый запрос к LightRAG
- Все запросы к `/lightrag/*` автоматически получают workspace header

```python
# Автоматически добавляется в каждый запрос:
headers["X-Workspace"] = str(current_user["id"])
```

### 2. LightRAG Workspace Middleware

**Middleware** (`lightrag/lightrag/api/lightrag_server.py`):
- Перехватывает все входящие запросы
- Читает `X-Workspace` или `LIGHTRAG-WORKSPACE` header
- Устанавливает workspace в ContextVar для текущего запроса

```python
class WorkspaceMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        workspace = request.headers.get("X-Workspace")
        if workspace:
            set_request_workspace(workspace)
        try:
            response = await call_next(request)
            return response
        finally:
            clear_request_workspace()
```

### 3. Storage Layer Isolation

**Shared Storage** (`lightrag/lightrag/kg/shared_storage.py`):
- Использует ContextVar для хранения request-specific workspace
- Функция `get_final_namespace()` автоматически использует workspace из контекста
- Все storage операции (KV, Vector, Graph) автоматически изолированы

```python
# Context variable для request-specific workspace
_request_workspace: ContextVar[Optional[str]] = ContextVar('request_workspace', default=None)

def get_final_namespace(namespace: str, workspace: str | None = None):
    # Проверяет request workspace override первым
    request_ws = _request_workspace.get()
    if request_ws is not None:
        workspace = request_ws
    # ...
    final_namespace = f"{workspace}:{namespace}"
    return final_namespace
```

## Как это работает

### Последовательность запроса:

1. **Фронтенд** → Запрос с JWT токеном
2. **Backend** → Извлекает user_id из токена → Добавляет `X-Workspace: {user_id}`
3. **LightRAG Middleware** → Устанавливает workspace в ContextVar
4. **Storage операции** → Автоматически используют правильный namespace: `{user_id}:{storage_type}`

### Пример:

**Пользователь 1** (id: `user-123`):
- Namespace для entities: `user-123:entities`
- Namespace для chunks: `user-123:chunks`
- Файлы: `working_dir/user-123/`

**Пользователь 2** (id: `user-456`):
- Namespace для entities: `user-456:entities`
- Namespace для chunks: `user-456:chunks`
- Файлы: `working_dir/user-456/`

## Изоляция данных

### Файловая система:
- JSON KV: `working_dir/{workspace}/kv_store_{namespace}.json`
- Документы: `input_dir/{workspace}/`

### База данных (PostgreSQL, MongoDB, etc.):
- Ключи префиксируются: `{workspace}:{namespace}:{key}`
- Векторы: Метаданные содержат workspace
- Граф: Узлы и рёбра разделены по workspace

### Блокировки:
- Разные workspace работают параллельно
- Один workspace - последовательно (для консистентности)

## Workspace Manager (опционально)

**Workspace Manager** (`lightrag/lightrag/api/workspace_manager.py`):
- Создаёт и кеширует LightRAG инстансы для разных workspace
- Оптимизирует память и производительность
- Автоматически инициализирует storage для новых workspace

```python
# Используется только если нужно создавать отдельные инстансы
manager = get_workspace_manager()
rag_instance = await manager.get_instance(workspace="user-123")
```

## Обратная совместимость

- Старые запросы без `X-Workspace` header используют default workspace
- Существующие данные остаются в default workspace
- Новые пользователи автоматически получают изолированные workspace

## Тестирование

### Проверка изоляции:

```bash
# Пользователь 1
curl -H "Authorization: Bearer {token1}" \
     -H "Content-Type: application/json" \
     -d '{"text":"Test data user 1"}' \
     http://backend:3333/lightrag/documents/text

# Пользователь 2
curl -H "Authorization: Bearer {token2}" \
     -H "Content-Type: application/json" \
     -d '{"text":"Test data user 2"}' \
     http://backend:3333/lightrag/documents/text

# Пользователь 1 не должен видеть данные пользователя 2
curl -H "Authorization: Bearer {token1}" \
     http://backend:3333/lightrag/documents
```

## Безопасность

- ✅ Аутентификация через JWT токены
- ✅ Автоматическая изоляция данных по user_id
- ✅ Backend контролирует workspace (пользователь не может подделать)
- ✅ Проверка прав доступа на уровне Backend
- ✅ LightRAG получает workspace только от доверенного Backend

## Производительность

- ContextVar - очень быстрый (thread-local для async)
- Нет overhead при создании новых инстансов
- Эффективное кеширование в Workspace Manager
- Параллельная работа разных workspace
