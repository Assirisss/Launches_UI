# Email Verification Setup Guide

## Обзор

Система email верификации реализована и готова к использованию. Пользователи теперь должны подтверждать свой email адрес после регистрации с помощью 6-значного кода.

## Что было реализовано

### Backend

1. ✅ **Модели данных**
   - Добавлено поле `is_verified` в модель User
   - Создана модель `EmailVerificationCode` для проверки кода
   - Создана модель `EmailVerificationStatus` для статуса верификации
   - Создана модель `RegistrationResponse` для ответа при регистрации

2. ✅ **База данных**
   - Таблица `email_verification_codes` для хранения кодов
   - Обновлена таблица `users` с полем `is_verified`
   - Автоматическая инициализация при старте приложения

3. ✅ **Email сервис (SendGrid)**
   - Интеграция с SendGrid API
   - Красивый HTML шаблон для писем с кодом
   - Fallback режим для разработки (логирование кодов в консоль)

4. ✅ **Сервис верификации**
   - Генерация 6-значных кодов
   - Срок действия кода: 10 минут
   - Максимум попыток ввода: 5
   - Блокировка на 10 минут после исчерпания попыток
   - Cooldown 60 секунд между повторными отправками

5. ✅ **API Endpoints**
   - `POST /auth/register` - создание неактивного аккаунта и отправка кода
   - `POST /auth/verify-email` - проверка кода и активация аккаунта
   - `POST /auth/resend-verification` - повторная отправка кода
   - `GET /auth/verification-status/{user_id}` - статус верификации
   - `POST /auth/login` - проверка верификации при входе

### Frontend

1. ✅ **Страница верификации (`EmailVerificationPage.jsx`)**
   - 6 отдельных полей для ввода кода (улучшенный UX)
   - Автоматический переход между полями
   - Поддержка вставки кода из буфера обмена
   - Автоматическая отправка при вводе всех 6 цифр
   - Таймер истечения кода
   - Счетчик оставшихся попыток
   - Кнопка повторной отправки с cooldown
   - Обработка блокировки аккаунта

2. ✅ **Обновленные страницы**
   - `RegisterPage.jsx` - перенаправление на верификацию после регистрации
   - `LoginPage.jsx` - обработка неверифицированных пользователей
   - Роут `/verify-email` в `App.jsx`

3. ✅ **API клиент**
   - Методы для верификации email
   - Методы для повторной отправки кода
   - Метод для получения статуса верификации

## Настройка Resend

### Быстрый старт (у вас уже есть API ключ!)

Добавьте следующие переменные в ваш `.env` файл:

```bash
# Resend Email Service
RESEND_API_KEY=re_gYyyZWgV_GCJithCgrzbnVhtDd8xSxSxW
EMAIL_FROM=onboarding@resend.dev
EMAIL_FROM_NAME="Launches UI"
```

**Где:**
- `RESEND_API_KEY` - ваш API ключ Resend (уже есть!)
- `EMAIL_FROM` - используйте `onboarding@resend.dev` для начала (тестовый email)
- `EMAIL_FROM_NAME` - имя отправителя

### Установка зависимостей

```bash
# С Poetry
poetry install

# Или добавить resend вручную
poetry add resend

# С Docker (автоматически)
docker-compose up --build
```

### Готово!

Система готова к отправке email. При регистрации коды будут отправляться через Resend.

### Для Production (опционально)

Для использования своего домена:

1. Войдите в [Resend Dashboard](https://resend.com/domains)
2. Добавьте свой домен
3. Настройте DNS записи (SPF, DKIM)
4. Обновите `EMAIL_FROM=noreply@yourdomain.com`

Подробнее см. [RESEND_SETUP.md](RESEND_SETUP.md)

## Режим разработки (без Resend)

Если вы не настроите Resend, система будет работать в режиме разработки:
- Коды верификации будут логироваться в консоль сервера
- Email не будут отправляться реально
- Все остальные функции будут работать нормально

Просто посмотрите в логи сервера, чтобы увидеть сгенерированный код:

```
INFO: 🔐 VERIFICATION CODE for user@example.com: 123456
```

## Тестирование

### 1. Регистрация нового пользователя

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "email": "test@example.com",
    "password": "password123"
  }'
```

Ответ:
```json
{
  "user_id": "uuid-here",
  "email": "test@example.com",
  "message": "Registration successful! Verification code sent to test@example.com"
}
```

### 2. Проверка статуса верификации

```bash
curl http://localhost:8000/api/v1/auth/verification-status/{user_id}
```

### 3. Верификация email

```bash
curl -X POST http://localhost:8000/api/v1/auth/verify-email \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "uuid-here",
    "code": "123456"
  }'
```

### 4. Повторная отправка кода

```bash
curl -X POST "http://localhost:8000/api/v1/auth/resend-verification?user_id=uuid-here"
```

## Установка зависимостей

```bash
# Backend
pip install sendgrid

# Or using requirements.txt
pip install -r requirements.txt
```

## Логика работы

```
1. Пользователь регистрируется
   ↓
2. Создается неактивированный аккаунт (is_verified=False)
   ↓
3. Генерируется 6-значный код (срок действия 10 минут)
   ↓
4. Код отправляется на email через SendGrid
   ↓
5. Пользователь вводит код на странице верификации
   ↓
6. Backend проверяет код:
   - Если верен → активирует аккаунт, выдает токен
   - Если неверен → уменьшает счетчик попыток
   - Если попытки закончились → блокирует на 10 минут
   ↓
7. Пользователь может войти в систему
```

## Безопасность

✅ **Реализованные меры безопасности:**
- Коды действительны только 10 минут
- Максимум 5 попыток ввода кода
- Временная блокировка (10 минут) при исчерпании попыток
- Cooldown 60 секунд между повторными отправками
- Коды привязаны к конкретному user_id
- Проверка верификации при каждом входе
- Автоматическое удаление старых кодов

## Troubleshooting

### Письма не приходят

1. **Проверьте API ключ**: убедитесь, что `RESEND_API_KEY` правильный
2. **Проверьте EMAIL_FROM**: используйте `onboarding@resend.dev` для тестов
3. **Проверьте спам**: письма могут попадать в спам
4. **Проверьте логи**: ошибки Resend логируются на сервере
5. **Проверьте лимиты**: бесплатный план - 3000 писем/месяц (100/день)

### Код истекает слишком быстро

Измените константу в `backend/app/services/email_verification_service.py`:
```python
CODE_EXPIRATION_MINUTES = 10  # Увеличьте, если нужно
```

### Пользователь не может войти

Убедитесь, что:
1. Email верифицирован (`is_verified=True` в базе данных)
2. Пользователь активирован (`is_active=True`)
3. Нет активных блокировок в таблице `login_attempts`

## Дополнительная информация

- Resend документация: https://resend.com/docs
- Бесплатный план: 3,000 emails/месяц (100/день)
- Dashboard: https://resend.com
- Подробная инструкция: [RESEND_SETUP.md](RESEND_SETUP.md)
- Для production: настройте свой домен для лучшей доставляемости

