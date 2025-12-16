# 🔧 Решение проблем с Docker контейнерами

## Почему контейнеры закрываются сами по себе?

### Основные причины:

1. **Зависимости не готовы**
   - `launches-ui` зависит от `lightrag` и `qdrant`
   - `depends_on` только ждет запуска, но не готовности сервисов
   - Решение: добавить health checks

2. **Ошибки при запуске**
   - Приложение падает с ошибкой
   - Неправильные переменные окружения
   - Решение: проверить логи

3. **Проблемы с портами**
   - Порт уже занят
   - Конфликт портов
   - Решение: проверить занятые порты

4. **Недостаточно ресурсов**
   - Нехватка памяти
   - Решение: проверить ресурсы Docker

## Как проверить:

### 1. Проверить статус контейнеров:
```bash
docker-compose ps -a
```

### 2. Посмотреть логи:
```bash
# Логи всех сервисов
docker-compose logs

# Логи конкретного сервиса
docker-compose logs launches-ui
docker-compose logs lightrag
docker-compose logs qdrant

# Последние 100 строк
docker-compose logs --tail=100 launches-ui
```

### 3. Проверить, почему контейнер остановился:
```bash
docker inspect launches-ui | grep -A 10 "State"
```

### 4. Запустить в интерактивном режиме для отладки:
```bash
docker-compose run --rm launches-ui /bin/bash
```

## Решения:

### Решение 1: Добавить health checks

Обновите `docker-compose.yml`:

```yaml
services:
  qdrant:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:6333/health"]
      interval: 10s
      timeout: 5s
      retries: 5

  lightrag:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9621/health"]
      interval: 10s
      timeout: 5s
      retries: 5
    depends_on:
      qdrant:
        condition: service_healthy

  launches-ui:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      timeout: 5s
      retries: 5
    depends_on:
      qdrant:
        condition: service_healthy
      lightrag:
        condition: service_healthy
```

### Решение 2: Добавить wait скрипт

Создайте `wait-for-services.sh`:

```bash
#!/bin/bash
set -e

host="$1"
port="$2"
shift 2
cmd="$@"

until nc -z "$host" "$port"; do
  >&2 echo "Waiting for $host:$port..."
  sleep 1
done

>&2 echo "$host:$port is available"
exec $cmd
```

### Решение 3: Проверить переменные окружения

Убедитесь, что все необходимые переменные установлены в `.env` файле.

### Решение 4: Запустить с логированием

```bash
docker-compose up --build
```

Это покажет все логи в реальном времени.

## Быстрая диагностика:

```bash
# 1. Проверить, что Docker запущен
docker ps

# 2. Проверить логи
docker-compose logs --tail=50

# 3. Пересобрать и запустить
docker-compose down
docker-compose up --build -d

# 4. Проверить статус
docker-compose ps
```

