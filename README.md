# Launches UI

UI интерфейс для продюсеров запусков.

## 🚀 Начало работы

### Требования

- Python 3.12+
- Poetry
- Git

### Установка

1. Клонируйте репозиторий:
```bash
git clone <repository-url>
cd Launches_UI
```

2. Установите зависимости через Poetry:
```bash
poetry install
```

3. Активируйте виртуальное окружение:
```bash
poetry shell
```

### Разработка

Запуск приложения:
```bash
poetry run uvicorn main:app --reload
```

## 📁 Структура проекта

```
Launches_UI/
├── pyproject.toml      # Конфигурация Poetry
├── README.md          # Документация
└── .gitignore         # Git ignore файл
```

## 🛠 Технологии

- **Python 3.12+**
- **FastAPI** - веб-фреймворк
- **Poetry** - управление зависимостями

## 📝 Лицензия

MIT

