# Настройка Polza.AI для LightRAG

## Что такое Polza.AI?

[Polza.AI](https://polza.ai/) — это российский агрегатор API для доступа к 250+ моделям ИИ через единый интерфейс. Сервис предоставляет OpenAI-совместимый API, что позволяет легко интегрировать его с LightRAG.

## Шаги настройки

### 1. Регистрация на Polza.AI

1. Перейдите на [https://polza.ai/](https://polza.ai/)
2. Зарегистрируйте аккаунт
3. Пополните баланс (можно использовать российские банковские карты)

### 2. Получение API ключа

1. Войдите в личный кабинет Polza.AI
2. Перейдите в раздел API ключей
3. Создайте новый API ключ
4. Скопируйте ключ

### 3. Настройка .env файла

Откройте файл `lightrag/.env` и замените:

```env
LLM_BINDING_API_KEY=your_polza_ai_api_key_here
EMBEDDING_BINDING_API_KEY=your_polza_ai_api_key_here
```

На ваш реальный API ключ от Polza.AI:

```env
LLM_BINDING_API_KEY=pza_xxxxxxxxxxxxxxxxxxxxx
EMBEDDING_BINDING_API_KEY=pza_xxxxxxxxxxxxxxxxxxxxx
```

### 4. Выбор модели

В файле `.env` вы можете изменить модель:

```env
LLM_MODEL=gpt-4o  # или другая модель, доступная в Polza.AI
```

Доступные модели можно посмотреть в документации Polza.AI или в личном кабинете.

### 5. Проверка API endpoint

По умолчанию используется:
```env
LLM_BINDING_HOST=https://api.polza.ai/v1
EMBEDDING_BINDING_HOST=https://api.polza.ai/v1
```

Если Polza.AI использует другой endpoint, уточните его в документации и обновите эти значения.

## Преимущества Polza.AI

- ✅ Единый API для 250+ моделей
- ✅ Оплата по токенам без скрытых платежей
- ✅ Пополнение российскими картами
- ✅ Русскоязычная поддержка
- ✅ Работает без VPN
- ✅ Высокая доступность (99% аптайм)

## Запуск

После настройки API ключей запустите Docker:

```bash
docker-compose up --build
```

LightRAG будет использовать Polza.AI для всех LLM и embedding запросов.

## Альтернатива: Прямой OpenAI

Если вы хотите использовать прямой OpenAI API вместо Polza.AI, раскомментируйте соответствующие строки в `.env`:

```env
# LLM_BINDING_HOST=https://api.openai.com/v1
# LLM_BINDING_API_KEY=your_openai_api_key_here
```

И закомментируйте настройки Polza.AI.

