# Dockerfile for Launches UI FastAPI application
# Stage 1: Build frontend
FROM node:20-alpine AS frontend-builder

WORKDIR /app/frontend

# Copy frontend files
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# Stage 2: Python backend
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    netcat-openbsd \
    ffmpeg \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry
RUN pip install --no-cache-dir poetry==1.8.3

# Configure Poetry: Don't create virtual environment, install dependencies to system
ENV POETRY_NO_INTERACTION=1 \
    POETRY_VENV_IN_PROJECT=0 \
    POETRY_CACHE_DIR=/tmp/poetry_cache

# Copy dependency files
COPY pyproject.toml poetry.lock* ./

# Install dependencies
RUN poetry install --no-dev --no-root && rm -rf $POETRY_CACHE_DIR

# Copy application code
COPY . .

# Copy built frontend from builder stage
COPY --from=frontend-builder /app/frontend/dist ./static

# Install the application itself
RUN poetry install --no-dev

# Create non-root user for security
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose port (default FastAPI port)
EXPOSE 8000

# Run the application
# Note: Using 1 worker to avoid issues with in-memory task storage (TranscriptionManager)
# For WebSocket connections and task tracking, single worker is required
# If you need multiple workers, consider using Redis for task storage
# Параметры:
# --timeout-keep-alive 300: увеличенный таймаут для долгих запросов (транскрибация)
# --limit-max-requests 0: без лимита на количество запросов (для long-running сервиса)
# --ws-max-size: максимальный размер WebSocket сообщения (для больших результатов транскрибации)
CMD ["poetry", "run", "uvicorn", "backend.app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--timeout-keep-alive", "300", \
     "--limit-max-requests", "0", \
     "--ws-max-size", "16777216"]

