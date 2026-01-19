# Resend Email Setup Guide

## Обзор

Система использует [Resend](https://resend.com) для отправки email верификации. Resend - современный email сервис с простым API и отличной доставляемостью.

## Быстрый старт

### Шаг 1: Получить API ключ Resend

У вас уже есть API ключ:
```
re_gYyyZWgV_GCJithCgrzbnVhtDd8xSxSxW
```

### Шаг 2: Настроить переменные окружения

Создайте или обновите файл `.env` в корне проекта:

```bash
# Resend Email Service
RESEND_API_KEY=re_gYyyZWgV_GCJithCgrzbnVhtDd8xSxSxW
EMAIL_FROM=onboarding@resend.dev
EMAIL_FROM_NAME="Launches UI"
```

**Важно:**
- `EMAIL_FROM` - для начала используйте `onboarding@resend.dev` (тестовый email Resend)
- Для production настройте свой домен (см. ниже)

### Шаг 3: Установить зависимости

```bash
# С Poetry
poetry install

# Или добавить вручную
poetry add resend
```

### Шаг 4: Запустить сервер

```bash
# С Poetry
poetry run uvicorn backend.app.main:app --reload

# Или с Docker
docker-compose up --build
```

Теперь при регистрации email с кодом будет отправляться через Resend!

## Настройка собственного домена (Production)

### 1. Добавить домен в Resend

1. Войдите в [Resend Dashboard](https://resend.com/domains)
2. Нажмите **Add Domain**
3. Введите ваш домен (например, `launches-ui.com`)
4. Следуйте инструкциям для добавления DNS записей:
   - SPF запись
   - DKIM записи
   - DMARC запись (опционально)

### 2. Подождать верификации

После добавления DNS записей Resend автоматически верифицирует домен (обычно 5-10 минут).

### 3. Обновить EMAIL_FROM

После верификации домена обновите `.env`:

```bash
EMAIL_FROM=noreply@launches-ui.com
# или
EMAIL_FROM=hello@launches-ui.com
```

## Преимущества Resend

✅ **Простота:**
- Минимальная настройка
- Простой API
- Отличная документация

✅ **Бесплатный план:**
- 3,000 emails/месяц бесплатно
- 100 emails/день
- Достаточно для большинства проектов

✅ **Доставляемость:**
- Высокий inbox rate
- Автоматическая оптимизация
- Детальная аналитика

✅ **Developer Experience:**
- React Email интеграция
- TypeScript поддержка
- Webhooks для событий

## Тестирование

### Отправка тестового email

```python
import resend

resend.api_key = "re_gYyyZWgV_GCJithCgrzbnVhtDd8xSxSxW"

params = {
    "from": "Launches UI <onboarding@resend.dev>",
    "to": ["your-email@example.com"],
    "subject": "Тест",
    "html": "<strong>Привет из Resend!</strong>",
}

email = resend.Emails.send(params)
print(email)
```

### Проверка в Dashboard

Все отправленные email можно посмотреть в [Resend Logs](https://resend.com/emails).

## Режим разработки

Если `RESEND_API_KEY` не настроен, система работает в dev режиме:
- Коды логируются в консоль
- Email не отправляются реально
- Все функции верификации работают

Пример лога:
```
INFO: 🔐 VERIFICATION CODE for user@example.com: 123456
```

## Мониторинг

### Логи отправки

Успешная отправка:
```
INFO: ✅ Verification email sent successfully to user@example.com (ID: abc123)
```

Ошибка:
```
ERROR: ❌ Error sending verification email to user@example.com: API error
```

### Dashboard

Смотрите статистику в [Resend Dashboard](https://resend.com/overview):
- Отправленные email
- Доставленные
- Открытые
- Кликнутые ссылки

## Troubleshooting

### Email не приходят

1. **Проверьте API ключ:**
   ```bash
   echo $RESEND_API_KEY
   ```

2. **Проверьте логи сервера:**
   Ищите ошибки от Resend

3. **Проверьте спам:**
   Email может попасть в спам при первой отправке

4. **Проверьте лимиты:**
   Бесплатный план: 100 emails/день, 3000/месяц

### Ошибка "Invalid API key"

Убедитесь, что API ключ:
- Скопирован полностью
- Начинается с `re_`
- Добавлен в `.env` файл
- Сервер перезапущен после изменения `.env`

### Email приходят в спам

Для production:
1. Настройте свой домен
2. Добавьте все DNS записи (SPF, DKIM, DMARC)
3. Прогрейте домен (начните с малого объема)

## Установка и запуск

### С Poetry (локальная разработка)

```bash
# Установить зависимости
poetry install

# Запустить сервер
poetry run uvicorn backend.app.main:app --reload
```

### С Docker

```bash
# Собрать и запустить
docker-compose up --build

# Или в фоне
docker-compose up -d --build
```

Docker уже настроен правильно:
- ✅ Использует Poetry для установки зависимостей
- ✅ Resend будет установлен автоматически из `pyproject.toml`
- ✅ Переменные окружения берутся из `.env` файла

### Проверка установки

```bash
# Проверить что resend установлен
poetry show resend

# Или в Docker контейнере
docker-compose exec backend poetry show resend
```

## Полезные ссылки

- [Resend Dashboard](https://resend.com)
- [Документация](https://resend.com/docs)
- [Python SDK](https://github.com/resend/resend-python)
- [Примеры](https://resend.com/docs/send-with-python)
- [Pricing](https://resend.com/pricing)

## Поддержка

Есть вопросы? 
- Документация Resend: https://resend.com/docs
- Email: support@resend.com

