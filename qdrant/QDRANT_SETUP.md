# Настройка Qdrant для LightRAG

## Текущий статус

Qdrant запущен и доступен:
- **HTTP API**: `http://localhost:6333`
- **gRPC**: `localhost:6334`
- **Внутри Docker сети**: `http://qdrant:6333`

## Интеграция с LightRAG

### Шаг 1: Обновить .env файл LightRAG

Откройте файл `lightrag/.env` и найдите секцию с настройками хранилища.

Раскомментируйте и настройте:

```env
# Использовать Qdrant для векторного хранилища
LIGHTRAG_VECTOR_STORAGE=QdrantVectorDBStorage
QDRANT_URL=http://qdrant:6333
```

**Важно**: Используйте `http://qdrant:6333` (имя сервиса из docker-compose), а не `localhost`, так как LightRAG работает внутри Docker сети.

### Шаг 2: Перезапустить LightRAG

```bash
docker-compose restart lightrag
```

### Шаг 3: Проверить работу

После перезапуска LightRAG будет использовать Qdrant для хранения эмбеддингов.

Проверить коллекции в Qdrant:

```bash
curl http://localhost:6333/collections
```

## Преимущества Qdrant

- ✅ Высокая производительность для векторного поиска
- ✅ Масштабируемость для больших объемов данных
- ✅ Персистентное хранилище (данные сохраняются в `qdrant/data/`)
- ✅ Поддержка метаданных и фильтрации

## Управление данными

### Просмотр коллекций

```bash
curl http://localhost:6333/collections
```

### Удаление коллекции (осторожно!)

```bash
curl -X DELETE http://localhost:6333/collections/{collection_name}
```

### Очистка всех данных

Остановите контейнер и удалите папку:

```bash
docker-compose stop qdrant
rm -rf qdrant/data/*
docker-compose start qdrant
```

## Мониторинг

Логи Qdrant:

```bash
docker-compose logs -f qdrant
```

Статус контейнера:

```bash
docker-compose ps qdrant
```

