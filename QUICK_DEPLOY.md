# ⚡ БЫСТРЫЙ ДЕПЛОЙ - ШПАРГАЛКА

## 📝 Чеклист перед деплоем

- [ ] Docker и Docker Compose установлены на сервере
- [ ] Есть Telegram API ID и HASH (получить на https://my.telegram.org/apps)
- [ ] Есть домен (опционально, но рекомендуется)

**Примечание:** Polza.AI API ключ НЕ нужен для деплоя! Каждый пользователь вводит свой ключ в настройках приложения после регистрации.

---

## 🚀 КОМАНДЫ ДЛЯ БЫСТРОГО СТАРТА

### На сервере:

```bash
# 1. Клонируйте проект
cd /opt
git clone <your-repo-url> Launches_UI
cd Launches_UI

# 2. Создайте .env из примера
cp .env.example .env

# 3. Сгенерируйте секреты
echo "JWT_SECRET=$(openssl rand -hex 32)" >> .env.production
echo "POSTGRES_PASSWORD=$(openssl rand -base64 32)" >> .env.production

# 4. Отредактируйте .env (вставьте реальные значения)
nano .env
```

---

## 🔐 ЧТО ОБЯЗАТЕЛЬНО ИЗМЕНИТЬ В .ENV:

```env
# 1. PostgreSQL пароль
POSTGRES_PASSWORD=ваш_сложный_пароль

# 2. JWT Secret (скопируйте из .env.production)
JWT_SECRET=результат_openssl_rand_hex_32

# 3. Telegram API
TELEGRAM_API_ID=ваш_id
TELEGRAM_API_HASH=ваш_hash

# 4. CORS для вашего домена!
CORS_ORIGINS=https://yourdomain.com,https://www.yourdomain.com

# ВАЖНО: Polza.AI API ключ НЕ нужен в .env!
# Каждый пользователь вводит свой ключ в Настройках после регистрации
```

---

## 🏗️ ЗАПУСК

```bash
# Создайте директории
mkdir -p telegram_sessions materials qdrant/data lightrag/data/{rag_storage,inputs}

# Запустите
docker compose up -d --build

# Проверьте статус
docker compose ps
docker compose logs -f
```

---

## ✅ ПРОВЕРКА

```bash
# 1. Healthcheck
curl http://localhost:8000/health

# 2. Откройте в браузере
http://your-server-ip:8000

# 3. Зарегистрируйте первого пользователя (станет админом)
# 4. Войдите и добавьте свой Polza.AI API ключ в Настройках
```

---

## 🌐 NGINX + SSL (опционально)

```bash
# Установите Nginx и Certbot
sudo apt install -y nginx certbot python3-certbot-nginx

# Создайте конфиг
sudo nano /etc/nginx/sites-available/launches-ui
```

Вставьте:
```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    client_max_body_size 100M;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /transcribe {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

```bash
# Активируйте
sudo ln -s /etc/nginx/sites-available/launches-ui /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

# Получите SSL
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

---

## 🔄 ОБНОВЛЕНИЕ

```bash
docker compose down
git pull
docker compose up -d --build
```

---

## 🆘 ЧАСТЫЕ ПРОБЛЕМЫ

### Контейнеры не запускаются
```bash
docker compose logs
sudo chown -R $USER:$USER .
```

### Ошибка подключения к БД
```bash
docker compose restart postgres
docker compose logs postgres
```

### Frontend не загружается
```bash
docker compose up -d --build launches-ui
docker compose exec launches-ui ls -la /app/static
```

---

## 📊 ПОЛЕЗНЫЕ КОМАНДЫ

```bash
# Логи
docker compose logs -f

# Статус
docker compose ps

# Рестарт
docker compose restart launches-ui

# Бэкап БД
docker compose exec postgres pg_dump -U launches_user launches_db > backup.sql

# Очистка
docker system prune -a
```

---

**Готово! Приложение запущено** 🎉

Полная документация: см. `DEPLOYMENT.md`
