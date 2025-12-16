# Qdrant Vector Database

Qdrant - это векторная база данных для хранения и поиска эмбеддингов.

## Настройка

Qdrant запускается автоматически через docker-compose.

### Порты

- **HTTP API**: `http://localhost:6333`
- **gRPC**: `localhost:6334`
- **Web UI**: `http://localhost:6333/dashboard` (если доступен)

### Данные

Данные хранятся в `./qdrant/data/` и персистентны между перезапусками контейнера.

## Интеграция с LightRAG

Для использования Qdrant в LightRAG, обновите файл `lightrag/.env`:

```env
LIGHTRAG_VECTOR_STORAGE=QdrantVectorDBStorage
QDRANT_URL=http://qdrant:6333
```

После этого перезапустите контейнер LightRAG:

```bash
docker-compose restart lightrag
```

## Проверка работы

```bash
# Проверка статуса
curl http://localhost:6333/health

# Список коллекций
curl http://localhost:6333/collections
```

