# Contributing в 1C RAG MCP

Спасибо за интерес к проекту! Вот руководство для контрибьюторов.

## 🚀 Быстрый старт

### 1. Форк и клонирование

```bash
git clone https://github.com/YOUR_USERNAME/mcp-1c-v1.git
cd mcp-1c-v1
```

### 2. Создание `.env` файла

```bash
cp .env.example .env
# Отредактируйте при необходимости
```

### 3. Запуск проекта

```bash
# Production режим
make up

# Development режим (с MCP Inspector)
make up-dev

# Проверка статуса
docker compose ps
```

## 📝 Code Style

### Python

Проект использует **Ruff** для линтинга и форматирования:

```bash
# Проверка
make lint

# Форматирование
make format
```

**Правила:**
- Следуйте PEP 8
- Максимальная длина строки: 120 символов
- Используйте type hints
- Docstrings для всех публичных функций и классов

### Импорты

```python
# Стандартные библиотеки
import os
import logging

# Сторонние
import requests
from pydantic import BaseModel

# Локальные
from mcp.config import COLLECTION_NAME
from mcp.services.qdrant import qdrant_service
```

### Структура модулей MCP

```
mcp/
├── server.py          # Инициализация FastMCP
├── middleware.py       # Starlette middleware
├── config.py           # Конфигурация
├── tools/              # MCP инструменты
│   ├── search.py       # Поиск в документации
│   ├── pdf_search.py   # Поиск в PDF
│   └── admin.py        # Административные инструменты
├── services/           # Бизнес-логика
│   ├── embedding.py    # Эмбеддинги
│   └── qdrant.py       # Qdrant клиент
├── routes/             # HTTP routes
├── models/             # Pydantic модели
└── utils/              # Утилиты
```

## 🧪 Тестирование

```bash
# Все unit тесты
make test

# С покрытием
make test-cov

# Интеграционные тесты (требуется запущенный сервер)
make test-integration
```

**Правила:**
- Новый функционал = новые тесты
- Минимальное покрытие: 70%
- Используйте `pytest` и `unittest.mock`

## 🔀 Git Workflow

### Ветки

- `main` — стабильная версия
- `develop` — разработка
- `feature/<name>` — новые функции
- `fix/<name>` — исправления
- `docs/<name>` — документация

### Коммиты

Используйте [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: добавить поиск в PDF-документации
fix: исправить обработку ошибок в Qdrant
docs: обновить README
test: добавить тесты для embedding service
refactor: выделить QdrantService из mcp_server
```

### Pull Request

1. Создайте PR в `develop`
2. Убедитесь что CI прошёл (lint + test)
3. Опишите изменения
4. Добавьте скриншоты если изменился UI

## 📋 Чеклист перед PR

- [ ] Код отформатирован (`make format`)
- [ ] Линтер проходит (`make lint`)
- [ ] Тесты проходят (`make test`)
- [ ] Добавлены тесты для нового функционала
- [ ] Обновлена документация
- [ ] Использованы type hints
- [ ] Добавлены docstrings

## 🐛 Баг-репорты

При создании issue с багом укажите:

1. Версию проекта
2. Операционную систему
3. Шаги воспроизведения
4. Ожидаемое поведение
5. Фактическое поведение
6. Логи (`docker compose logs <service>`)

## 💡 Feature Requests

Опишите:
- Какую проблему решает функционал
- Как должно работать
- Примеры использования

## 📄 Лицензия

MIT License — см. [LICENSE](LICENSE)
