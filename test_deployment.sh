#!/bin/bash

# ===============================================
# Telegram Bot Worker - Pre-deployment Test
# ===============================================
# Этот скрипт проверяет готовность к деплою
# Запустите перед docker compose up

set -e  # Exit on error

echo "🔍 Проверка готовности к деплою Telegram Bot Worker"
echo "=================================================="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Counters
PASS=0
FAIL=0
WARN=0

# Helper functions
check_pass() {
    echo -e "${GREEN}✓${NC} $1"
    ((PASS++))
}

check_fail() {
    echo -e "${RED}✗${NC} $1"
    ((FAIL++))
}

check_warn() {
    echo -e "${YELLOW}⚠${NC} $1"
    ((WARN++))
}

# ===============================================
# 1. Проверка файлов
# ===============================================

echo "📁 Проверка файлов проекта..."
echo "-----------------------------------"

# Проверка docker-compose.yml
if [ -f "docker-compose.yml" ]; then
    if grep -q "telegram-worker:" docker-compose.yml; then
        check_pass "docker-compose.yml содержит telegram-worker"
    else
        check_fail "docker-compose.yml НЕ содержит telegram-worker сервис"
    fi
else
    check_fail "docker-compose.yml НЕ найден"
fi

# Проверка telegram_bot_worker/
if [ -d "telegram_bot_worker" ]; then
    check_pass "Директория telegram_bot_worker/ существует"

    # Проверка ключевых файлов
    required_files=(
        "telegram_bot_worker/main.py"
        "telegram_bot_worker/bot_manager.py"
        "telegram_bot_worker/database_sync.py"
        "telegram_bot_worker/database.py"
        "telegram_bot_worker/Dockerfile"
        "telegram_bot_worker/requirements.txt"
    )

    for file in "${required_files[@]}"; do
        if [ -f "$file" ]; then
            check_pass "$file"
        else
            check_fail "$file НЕ найден"
        fi
    done
else
    check_fail "Директория telegram_bot_worker/ НЕ найдена"
fi

# Проверка .env
if [ -f ".env" ]; then
    check_pass ".env файл существует"
else
    check_fail ".env файл НЕ найден (создайте из .env.example)"
fi

echo ""

# ===============================================
# 2. Проверка переменных окружения
# ===============================================

echo "🔐 Проверка переменных окружения..."
echo "-----------------------------------"

if [ -f ".env" ]; then
    # Функция для проверки переменной
    check_env_var() {
        var_name=$1
        required=$2

        if grep -q "^${var_name}=" .env; then
            value=$(grep "^${var_name}=" .env | cut -d '=' -f2-)

            # Проверка на placeholder значения
            if [[ "$value" == *"CHANGE_ME"* ]] || [[ "$value" == *"your_"* ]] || [ -z "$value" ]; then
                if [ "$required" = "true" ]; then
                    check_fail "$var_name установлен, но содержит placeholder/пустое значение"
                else
                    check_warn "$var_name содержит placeholder (необязательно, но рекомендуется)"
                fi
            else
                check_pass "$var_name установлен"
            fi
        else
            if [ "$required" = "true" ]; then
                check_fail "$var_name НЕ найдена в .env"
            else
                check_warn "$var_name НЕ найдена (необязательно)"
            fi
        fi
    }

    # Обязательные переменные
    check_env_var "POSTGRES_PASSWORD" true
    check_env_var "JWT_SECRET" true
    check_env_var "BOT_TOKEN_ENCRYPTION_KEY" true

    # Рекомендуемые
    check_env_var "TELEGRAM_API_ID" false
    check_env_var "TELEGRAM_API_HASH" false
    check_env_var "CORS_ORIGINS" false

else
    check_fail "Невозможно проверить переменные окружения (нет .env)"
fi

echo ""

# ===============================================
# 3. Проверка Docker
# ===============================================

echo "🐳 Проверка Docker..."
echo "-----------------------------------"

# Docker установлен
if command -v docker &> /dev/null; then
    docker_version=$(docker --version | awk '{print $3}' | sed 's/,//')
    check_pass "Docker установлен (версия: $docker_version)"
else
    check_fail "Docker НЕ установлен"
fi

# Docker Compose установлен
if command -v docker compose &> /dev/null; then
    compose_version=$(docker compose version | awk '{print $4}')
    check_pass "Docker Compose установлен (версия: $compose_version)"
else
    check_fail "Docker Compose НЕ установлен"
fi

# Docker daemon запущен
if docker info &> /dev/null; then
    check_pass "Docker daemon запущен"
else
    check_fail "Docker daemon НЕ запущен"
fi

echo ""

# ===============================================
# 4. Проверка docker-compose конфигурации
# ===============================================

echo "⚙️  Проверка docker-compose.yml..."
echo "-----------------------------------"

if command -v docker compose &> /dev/null && [ -f "docker-compose.yml" ]; then
    # Валидация синтаксиса
    if docker compose config &> /dev/null; then
        check_pass "docker-compose.yml синтаксис корректен"

        # Проверка сервисов
        services=$(docker compose config --services 2>/dev/null)

        required_services=("postgres" "telegram-worker" "launches-ui")
        for service in "${required_services[@]}"; do
            if echo "$services" | grep -q "^${service}$"; then
                check_pass "Сервис '$service' определен"
            else
                check_fail "Сервис '$service' НЕ определен в docker-compose.yml"
            fi
        done

        # Проверка healthcheck для telegram-worker
        if docker compose config | grep -A5 "telegram-worker:" | grep -q "healthcheck:"; then
            check_pass "telegram-worker имеет healthcheck"
        else
            check_warn "telegram-worker НЕ имеет healthcheck"
        fi

        # Проверка depends_on
        if docker compose config | grep -A10 "launches-ui:" | grep -q "telegram-worker"; then
            check_pass "launches-ui зависит от telegram-worker"
        else
            check_warn "launches-ui не имеет depends_on telegram-worker"
        fi

    else
        check_fail "docker-compose.yml содержит ошибки синтаксиса"
    fi
else
    check_warn "Невозможно проверить docker-compose.yml"
fi

echo ""

# ===============================================
# 5. Проверка портов
# ===============================================

echo "🔌 Проверка доступности портов..."
echo "-----------------------------------"

check_port() {
    port=$1
    service=$2

    if command -v netstat &> /dev/null; then
        if netstat -tuln 2>/dev/null | grep -q ":${port} "; then
            check_warn "Порт $port ($service) уже занят"
        else
            check_pass "Порт $port ($service) свободен"
        fi
    elif command -v ss &> /dev/null; then
        if ss -tuln 2>/dev/null | grep -q ":${port} "; then
            check_warn "Порт $port ($service) уже занят"
        else
            check_pass "Порт $port ($service) свободен"
        fi
    else
        check_warn "Невозможно проверить порт $port (нет netstat/ss)"
    fi
}

check_port 80 "nginx (HTTP)"
check_port 443 "nginx (HTTPS)"

echo ""

# ===============================================
# 6. Проверка Python зависимостей Worker
# ===============================================

echo "📦 Проверка зависимостей Worker..."
echo "-----------------------------------"

if [ -f "telegram_bot_worker/requirements.txt" ]; then
    check_pass "requirements.txt существует"

    # Проверка ключевых зависимостей
    required_deps=("aiogram" "asyncpg" "fastapi" "uvicorn" "cryptography")
    for dep in "${required_deps[@]}"; do
        if grep -q "$dep" telegram_bot_worker/requirements.txt; then
            check_pass "$dep в requirements.txt"
        else
            check_fail "$dep НЕ найден в requirements.txt"
        fi
    done
else
    check_fail "telegram_bot_worker/requirements.txt НЕ найден"
fi

echo ""

# ===============================================
# 7. Проверка Backend интеграции
# ===============================================

echo "🔗 Проверка Backend интеграции..."
echo "-----------------------------------"

# Проверка telegram_bot_service.py
if [ -f "backend/app/services/telegram_bot_service.py" ]; then
    check_pass "telegram_bot_service.py существует"

    if grep -q "TELEGRAM_WORKER_URL" backend/app/services/telegram_bot_service.py; then
        check_pass "telegram_bot_service.py использует TELEGRAM_WORKER_URL"
    else
        check_fail "telegram_bot_service.py НЕ использует TELEGRAM_WORKER_URL"
    fi
else
    check_fail "backend/app/services/telegram_bot_service.py НЕ найден"
fi

# Проверка telegram_bot.py router
if [ -f "backend/app/routers/telegram_bot.py" ]; then
    check_pass "telegram_bot.py router существует"
else
    check_fail "backend/app/routers/telegram_bot.py НЕ найден"
fi

echo ""

# ===============================================
# 8. Итоги
# ===============================================

echo "=================================================="
echo "📊 Итоги проверки:"
echo "=================================================="
echo -e "${GREEN}✓ Успешно:${NC} $PASS"
echo -e "${YELLOW}⚠ Предупреждения:${NC} $WARN"
echo -e "${RED}✗ Ошибки:${NC} $FAIL"
echo ""

if [ $FAIL -eq 0 ]; then
    echo -e "${GREEN}🎉 Все обязательные проверки пройдены!${NC}"
    echo ""
    echo "Следующие шаги:"
    echo "1. Убедитесь, что .env заполнен корректными значениями"
    echo "2. Запустите: docker compose build"
    echo "3. Запустите: docker compose up -d"
    echo "4. Проверьте: docker compose ps"
    echo ""
    echo "📚 Полная инструкция: DEPLOYMENT_GUIDE.md"
    exit 0
else
    echo -e "${RED}❌ Обнаружены критические ошибки!${NC}"
    echo ""
    echo "Исправьте ошибки выше перед деплоем."
    echo ""
    echo "Помощь:"
    echo "- Проверьте все файлы в telegram_bot_worker/"
    echo "- Создайте .env из .env.example"
    echo "- Убедитесь, что Docker установлен и запущен"
    echo ""
    exit 1
fi
