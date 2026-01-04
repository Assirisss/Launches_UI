# 🚀 ИНСТРУКЦИЯ ПО ДЕПЛОЮ НА СЕРВЕР

## 📋 Требования на сервере

- Ubuntu 20.04+ / Debian 11+ (или любой Linux с systemd)
- Docker 20.10+
- Docker Compose 2.0+
- Минимум 2GB RAM
- Минимум 10GB свободного места

---

## 🔧 ШАГ 1: Подготовка сервера

### 1.1 Подключитесь к серверу

```bash
ssh user@your-server-ip
```

### 1.2 Установите Docker (если еще не установлен)

```bash
# Обновите пакеты
sudo apt update && sudo apt upgrade -y

# Установите зависимости
sudo apt install -y ca-certificates curl gnupg lsb-release

# Добавьте GPG ключ Docker
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

# Добавьте репозиторий Docker
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Установите Docker
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Добавьте пользователя в группу docker
sudo usermod -aG docker $USER

# Перезайдите в систему для применения изменений
exit
```

### 1.3 Проверьте установку

```bash
docker --version
docker compose version
```

---

## 📦 ШАГ 2: Загрузка проекта на сервер

### Вариант A: Через Git (рекомендуется)

```bash
# Клонируйте репозиторий
cd /opt
sudo git clone https://github.com/your-username/Launches_UI.git
sudo chown -R $USER:$USER Launches_UI
cd Launches_UI
```

### Вариант B: Через scp (если нет Git)

```bash
# На локальной машине:
tar -czf launches-ui.tar.gz Launches_UI/
scp launches-ui.tar.gz user@your-server-ip:/opt/

# На сервере:
cd /opt
tar -xzf launches-ui.tar.gz
cd Launches_UI
```

---

## 🔐 ШАГ 3: Настройка переменных окружения

### 3.1 Создайте .env файл

```bash
cp .env.example .env
nano .env  # или используйте vim
```

### 3.2 ОБЯЗАТЕЛЬНО измените следующие значения:

```env
# ==========================================
# КРИТИЧЕСКИ ВАЖНЫЕ НАСТРОЙКИ!
# ==========================================

# 1. POSTGRES PASSWORD
POSTGRES_PASSWORD=ваш_очень_сложный_пароль_123ABC!@#

# 2. JWT SECRET (сгенерируйте новый!)
# Используйте команду: openssl rand -hex 32
JWT_SECRET=ваш_уникальный_jwt_секрет_минимум_32_символа

# 3. TELEGRAM API (получите на https://my.telegram.org/apps)
TELEGRAM_API_ID=ваш_telegram_id
TELEGRAM_API_HASH=ваш_telegram_hash

# 4. CORS - УКАЖИТЕ ВАШ ДОМЕН!
CORS_ORIGINS=https://yourdomain.com,https://www.yourdomain.com

# ВАЖНО: POLZA.AI API ключ НЕ нужен в .env!
# Каждый пользователь вводит свой ключ в настройках приложения
# (Настройки -> API ключ) после регистрации
```

### 3.3 Команды для генерации секретов

```bash
# Генерация JWT_SECRET
openssl rand -hex 32

# Генерация сложного пароля для PostgreSQL
openssl rand -base64 32
```

### 3.4 Настройте LightRAG .env (если используете)

```bash
cd lightrag
cp .env.example .env
nano .env

# Укажите те же значения, что и в основном .env:
# - POLZA_AI_API_KEY
# - QDRANT_URL
```

---

## 🏗️ ШАГ 4: Запуск приложения

### 4.1 Создайте необходимые директории

```bash
mkdir -p telegram_sessions
mkdir -p materials
mkdir -p qdrant/data
mkdir -p lightrag/data/rag_storage
mkdir -p lightrag/data/inputs
```

### 4.2 Запустите Docker Compose

```bash
# Сборка и запуск всех сервисов
docker compose up -d --build

# Или просто запуск (если уже собирали)
docker compose up -d
```

### 4.3 Проверьте статус

```bash
# Проверьте, что все контейнеры запущены
docker compose ps

# Должны быть запущены:
# - launches-ui
# - postgres
# - qdrant
# - lightrag
```

### 4.4 Просмотр логов

```bash
# Все логи
docker compose logs -f

# Только основное приложение
docker compose logs -f launches-ui

# Только база данных
docker compose logs -f postgres
```

---

## ✅ ШАГ 5: Проверка работоспособности

### 5.1 Проверьте healthcheck

```bash
curl http://localhost:8000/health

# Ожидаемый ответ:
# {"status":"healthy"}
```

### 5.2 Откройте приложение в браузере

```
http://your-server-ip:8000
```

### 5.3 Зарегистрируйте первого пользователя

1. Откройте http://your-server-ip:8000
2. Нажмите "Регистрация"
3. Заполните данные
4. Первый пользователь автоматически получит права администратора
5. После входа перейдите в **Настройки** и добавьте свой **Polza.AI API ключ**

---

## 🌐 ШАГ 6: Настройка домена и HTTPS (опционально, но рекомендуется)

### 6.1 Установите Nginx

```bash
sudo apt install -y nginx certbot python3-certbot-nginx
```

### 6.2 Создайте конфиг Nginx

```bash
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
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # WebSocket support (для транскрибации)
    location /transcribe {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### 6.3 Активируйте конфиг

```bash
sudo ln -s /etc/nginx/sites-available/launches-ui /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 6.4 Получите SSL сертификат

```bash
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

### 6.5 Обновите CORS в .env

```bash
nano .env

# Обновите:
CORS_ORIGINS=https://yourdomain.com,https://www.yourdomain.com
```

### 6.6 Перезапустите приложение

```bash
docker compose restart launches-ui
```

---

## 🔄 Обновление приложения

### Через Git

```bash
cd /opt/Launches_UI

# Остановите контейнеры
docker compose down

# Получите последние изменения
git pull origin main

# Пересоберите и запустите
docker compose up -d --build
```

### Вручную

```bash
# Остановите контейнеры
docker compose down

# Загрузите новые файлы на сервер
# scp или rsync

# Пересоберите и запустите
docker compose up -d --build
```

---

## 🛠️ Полезные команды

### Управление контейнерами

```bash
# Остановить все сервисы
docker compose down

# Запустить все сервисы
docker compose up -d

# Перезапустить один сервис
docker compose restart launches-ui

# Посмотреть логи
docker compose logs -f launches-ui

# Зайти внутрь контейнера
docker compose exec launches-ui bash
```

### Резервное копирование базы данных

```bash
# Создать бэкап
docker compose exec postgres pg_dump -U launches_user launches_db > backup_$(date +%Y%m%d).sql

# Восстановить из бэкапа
cat backup_20240101.sql | docker compose exec -T postgres psql -U launches_user launches_db
```

### Очистка

```bash
# Удалить неиспользуемые образы
docker system prune -a

# Удалить все данные (ОСТОРОЖНО!)
docker compose down -v
```

---

## 🔒 Безопасность

### Рекомендуемые настройки

1. **Firewall**:
```bash
# Разрешите только необходимые порты
sudo ufw allow 22/tcp     # SSH
sudo ufw allow 80/tcp     # HTTP
sudo ufw allow 443/tcp    # HTTPS
sudo ufw enable
```

2. **Fail2Ban** (защита от брутфорса):
```bash
sudo apt install fail2ban
sudo systemctl enable fail2ban
sudo systemctl start fail2ban
```

3. **Автообновления безопасности**:
```bash
sudo apt install unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades
```

---

## 📊 Мониторинг

### Проверка использования ресурсов

```bash
# Использование CPU и памяти
docker stats

# Использование диска
docker system df
```

### Настройка автозапуска

Docker Compose автоматически настроен на перезапуск контейнеров (`restart: unless-stopped`).

---

## 🆘 Решение проблем

### Контейнеры не запускаются

```bash
# Проверьте логи
docker compose logs

# Проверьте права доступа
ls -la
sudo chown -R $USER:$USER .
```

### База данных не подключается

```bash
# Проверьте, что PostgreSQL запущен
docker compose ps postgres

# Проверьте логи
docker compose logs postgres

# Перезапустите базу
docker compose restart postgres
```

### Frontend не загружается

```bash
# Проверьте, что static файлы собрались
docker compose exec launches-ui ls -la /app/static

# Пересоберите контейнер
docker compose up -d --build launches-ui
```

---

## 📞 Поддержка

Если возникли проблемы:
1. Проверьте логи: `docker compose logs -f`
2. Проверьте .env файл
3. Убедитесь, что все порты доступны
4. Проверьте firewall настройки

---

**Готово! Ваше приложение развернуто и готово к использованию** 🎉
