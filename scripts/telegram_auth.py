#!/usr/bin/env python3
"""
⚠️ DEPRECATED: Этот скрипт больше не используется!

С версии 2.0 каждый пользователь авторизуется в Telegram через UI.
Перейдите в Настройки -> Авторизация Telegram в веб-интерфейсе.

Сессии создаются автоматически для каждого пользователя:
- telegram_session_{user_id}.session

Этот скрипт оставлен только для справки.
"""
import os
import sys
from pathlib import Path

# Добавляем корневую директорию в путь
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from telethon import TelegramClient
    from telethon.errors import SessionPasswordNeededError
except ImportError:
    print("❌ Telethon не установлен. Установите его: poetry add telethon")
    sys.exit(1)

# Загружаем переменные окружения
from dotenv import load_dotenv
load_dotenv()

api_id = os.getenv("TELEGRAM_API_ID")
api_hash = os.getenv("TELEGRAM_API_HASH")
session_name = os.getenv("TELEGRAM_SESSION_NAME", "telegram_session")

if not api_id or not api_hash:
    print("❌ Ошибка: TELEGRAM_API_ID и TELEGRAM_API_HASH должны быть установлены в .env файле")
    print("   Получите их на https://my.telegram.org/apps")
    sys.exit(1)

try:
    api_id_int = int(api_id)
except ValueError:
    print(f"❌ Ошибка: TELEGRAM_API_ID должен быть числом, получено: {api_id}")
    sys.exit(1)

print("🔐 Авторизация в Telegram...")
print(f"📁 Файл сессии будет сохранен как: {session_name}.session")
print()

async def main():
    client = TelegramClient(session_name, api_id_int, api_hash)
    
    await client.connect()
    
    if not await client.is_user_authorized():
        print("📱 Введите номер телефона (с кодом страны, например +79991234567):")
        phone = input("Телефон: ").strip()
        
        try:
            await client.send_code_request(phone)
            print("✅ Код подтверждения отправлен в Telegram")
            print("📱 Введите код подтверждения:")
            code = input("Код: ").strip()
            
            try:
                await client.sign_in(phone, code)
                print("✅ Авторизация успешна!")
            except SessionPasswordNeededError:
                print("🔒 Требуется пароль двухфакторной аутентификации:")
                password = input("Пароль 2FA: ").strip()
                await client.sign_in(password=password)
                print("✅ Авторизация успешна!")
        except Exception as e:
            print(f"❌ Ошибка авторизации: {e}")
            await client.disconnect()
            return
    else:
        print("✅ Уже авторизован!")
        me = await client.get_me()
        print(f"👤 Авторизован как: {me.first_name} {me.last_name or ''} (@{me.username or 'без username'})")
    
    await client.disconnect()
    print(f"\n✅ Файл сессии создан: {session_name}.session")
    print("   Теперь можно использовать парсинг Telegram постов!")

if __name__ == "__main__":
    import asyncio
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n❌ Прервано пользователем")
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
