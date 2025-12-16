#!/bin/bash

# Скрипт для обновления приложения на порту 8000

echo "🔄 Обновление приложения..."

# 1. Собираем фронтенд
echo "📦 Сборка фронтенда..."
cd frontend
npm run build
cd ..

# 2. Копируем в static
echo "📋 Копирование файлов в static..."
rm -rf static/*
cp -r frontend/dist/* static/

# 3. Исправляем пути к assets в index.html (Vite генерирует /assets/, а FastAPI монтирует на /assets/)
echo "🔧 Исправление путей к assets..."
sed -i '' 's|src="/static/assets/|src="/assets/|g' static/index.html
sed -i '' 's|href="/static/assets/|href="/assets/|g' static/index.html

echo "✅ Обновление завершено!"
echo ""
echo "🚀 Для запуска сервера выполните:"
echo "   poetry run uvicorn main:app --host 0.0.0.0 --port 8000"
echo ""
echo "   Или если используете Docker:"
echo "   docker-compose up --build -d launches-ui"
echo ""

