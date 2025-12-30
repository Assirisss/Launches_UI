#!/bin/bash

# Скрипт для запуска в режиме разработки с hot reload
# Frontend на порту 3000, Backend на порту 8000

echo "🚀 Запуск в режиме разработки..."
echo ""
echo "📋 Порты:"
echo "   - Frontend (Vite): http://localhost:3000"
echo "   - Backend (FastAPI): http://localhost:8000"
echo "   - LightRAG: http://localhost:9621"
echo "   - Qdrant: http://localhost:6333"
echo ""
echo "💡 Откройте http://localhost:3000 в браузере"
echo "   Изменения применяются автоматически!"
echo ""
echo "⏹️  Для остановки нажмите Ctrl+C"
echo ""

# Функция для очистки при выходе
cleanup() {
    echo ""
    echo "🛑 Остановка серверов..."
    kill $FRONTEND_PID $BACKEND_PID 2>/dev/null
    exit
}

# Обработка сигналов для корректного завершения
trap cleanup SIGINT SIGTERM

# Проверяем, что Poetry установлен
if ! command -v poetry &> /dev/null; then
    echo "❌ Poetry не установлен. Установите Poetry: https://python-poetry.org/docs/#installation"
    exit 1
fi

# Проверяем, что Node.js установлен
if ! command -v node &> /dev/null; then
    echo "❌ Node.js не установлен. Установите Node.js: https://nodejs.org/"
    exit 1
fi

# Проверяем зависимости frontend
if [ ! -d "frontend/node_modules" ]; then
    echo "📦 Установка зависимостей frontend..."
    cd frontend
    npm install
    cd ..
fi

# Запускаем backend в фоне
echo "🔧 Запуск Backend (FastAPI) на порту 8000..."
poetry run uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

# Небольшая задержка для запуска backend
sleep 2

# Запускаем frontend в фоне
echo "🎨 Запуск Frontend (Vite) на порту 3000..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "✅ Серверы запущены!"
echo ""
echo "📝 Логи:"
echo "   - Backend PID: $BACKEND_PID"
echo "   - Frontend PID: $FRONTEND_PID"
echo ""

# Ждем завершения
wait

