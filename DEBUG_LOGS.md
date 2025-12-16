# Где смотреть логи для отладки графа знаний

## 1. Логи в браузере (Фронтенд)

### Как открыть консоль:
- **Chrome/Edge**: `F12` или `Ctrl+Shift+I` (Windows/Linux) / `Cmd+Option+I` (Mac)
- **Firefox**: `F12` или `Ctrl+Shift+K` (Windows/Linux) / `Cmd+Option+K` (Mac)
- **Safari**: `Cmd+Option+C` (нужно включить Developer Menu в настройках)

### Что искать в консоли:
1. **LightRAG API URL** - проверьте, что URL правильный
2. **Graph data received** - данные получены от API
3. **Nodes count / Edges count** - количество узлов и рёбер
4. **Graph created successfully** - граф создан
5. **Loading graph into Sigma** - граф загружается в визуализатор
6. **Applying ForceAtlas2 layout** - применяется layout
7. **First node attributes** - координаты первого узла

### Ошибки:
- Если видите красные сообщения - это ошибки
- **Network errors** - проблемы с подключением к API
- **CORS errors** - проблемы с прокси

## 2. Логи сервера (Backend - FastAPI)

### Где смотреть:
- В терминале, где запущен `uvicorn main:app --reload`
- Или в логах Docker, если используете Docker

### Что искать:
- Запросы к `/graphs` endpoint
- Ошибки при обработке запросов

## 3. Логи LightRAG API

### Где смотреть:
- В терминале/Docker контейнере LightRAG
- Обычно на порту 9621

### Что искать:
- Обработка запросов к `/graphs`
- Ошибки при получении данных графа

## 4. Типичные проблемы и решения

### Граф не отображается, но легенда есть:
- ✅ Данные получены
- ❌ Проблема с визуализацией
- Проверьте логи: "Loading graph into Sigma", "Applying ForceAtlas2 layout"

### Пустая страница:
- Проверьте Network tab в DevTools
- Убедитесь, что запрос к `/graphs` возвращает данные
- Проверьте CORS настройки

### Ошибка CORS:
- Убедитесь, что прокси настроен в `vite.config.js`
- Проверьте, что LightRAG доступен на `localhost:9621`

