#!/bin/bash
# Скрипт для запуска приложения в Docker с проверкой зависимостей

set -e

echo "🐳 Запуск Docker контейнеров..."

# Проверяем, что Docker запущен
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker daemon не запущен. Запустите Docker Desktop."
    exit 1
fi

# Останавливаем существующие контейнеры
echo "🛑 Остановка существующих контейнеров..."
docker-compose down

# Запускаем контейнеры
echo "🚀 Запуск контейнеров..."
docker-compose up --build -d

# Ждем пока контейнеры запустятся
echo "⏳ Ожидание запуска контейнеров..."
sleep 5

# Проверяем статус
echo "📊 Статус контейнеров:"
docker-compose ps

# Показываем логи
echo ""
echo "📋 Последние логи launches-ui:"
docker-compose logs --tail=20 launches-ui

echo ""
echo "✅ Готово! Приложение доступно на http://localhost:8000"
echo ""
echo "Для просмотра логов в реальном времени:"
echo "  docker-compose logs -f launches-ui"
echo ""
echo "Для остановки:"
echo "  docker-compose down"

