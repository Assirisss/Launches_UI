FROM python:3.12-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir \
    aiogram==3.15.0 \
    asyncpg==0.29.0

# Copy bot code
COPY . .

# Run bot
CMD ["python", "main.py"]
