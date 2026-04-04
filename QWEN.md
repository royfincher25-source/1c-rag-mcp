# QWEN.md - 1C RAG MCP Server

## Project Overview

**1C RAG MCP** — это MCP (Model Context Protocol) сервер для работы с документацией конфигураций 1С Предприятие 8 с использованием RAG (Retrieval-Augmented Generation) и векторной базы данных Qdrant.

### Основные возможности

- **Мультивекторный поиск** с RRF (Reciprocal Rank Fusion)
- **Два векторных представления**: `object_name` и `friendly_name`
- **5 MCP-инструментов** для поиска и управления документацией
- **Интеграция с AI-клиентами**: VSCode Copilot, Cursor, Claude Desktop

### Архитектура

Система состоит из следующих компонентов:

| Компонент | Порт | Технология | Назначение |
|-----------|------|------------|------------|
| **Qdrant** | 6333, 6334 | Vector DB | Векторная база данных |
| **Embedding Service** | 5000 | FastAPI + SentenceTransformers | Генерация эмбеддингов |
| **Loader** | 8501 | Streamlit | Веб-интерфейс загрузки данных |
| **MCP Server** | 8001 | FastMCP (FastAPI) | RAG-сервер для MCP-клиентов |
| **MCP Inspector** | 6274, 6277 | TypeScript/React | Инструмент отладки (dev) |
| **Qdrant Web UI** | 8502 | Streamlit | Визуализация данных Qdrant |

### Структура проекта

```
mcp-1c-v1/
├── common/                  # Общие модули (конфигурация)
│   └── config.py            # Единый модуль конфигурации для всех сервисов
├── embeddings/              # Сервис эмбеддингов
│   ├── Dockerfile
│   ├── embedding_service.py # FastAPI сервер для генерации векторов
│   ├── config.json          # Конфигурация модели
│   └── requirements.txt
├── loader/                  # Загрузчик данных (Streamlit)
│   ├── Dockerfile
│   ├── loader.py            # Веб-интерфейс загрузки ZIP в Qdrant
│   └── config.py
├── mcp/                     # MCP RAG сервер
│   ├── Dockerfile
│   ├── mcp_server.py        # FastMCP сервер с 5 инструментами
│   ├── config.py            # Конфигурация сервера
│   ├── TOOLS.md             # Документация инструментов
│   └── MULTIVECTOR_SEARCH.md
├── inspector/               # MCP Inspector (TypeScript monorepo)
│   ├── client/              # React frontend
│   ├── server/              # Express backend
│   └── cli/                 # CLI tool
├── qdrant-webui/            # Web UI для просмотра Qdrant
├── tests/                   # Python тесты
│   ├── test_mcp_server.py
│   └── test_loader.py
├── article/                 # Статья и материалы
├── docs/                    # Дополнительная документация
├── docker-compose.yml       # Оркестрация всех сервисов
├── start.sh / stop.sh       # Скрипты управления сервисами
├── pyproject.toml           # Конфигурация pytest/coverage
└── ПолучитьТекст...epf      # 1C обработка для выгрузки конфигурации
```

## Key Files

| File | Description |
|------|-------------|
| `docker-compose.yml` | Конфигурация всех Docker-сервисов с лимитами памяти |
| `mcp/mcp_server.py` | Основной MCP сервер с 5 инструментами поиска |
| `embeddings/embedding_service.py` | FastAPI сервис для генерации эмбеддингов |
| `loader/loader.py` | Streamlit приложение для загрузки данных в Qdrant |
| `common/config.py` | Общий модуль конфигурации для всех сервисов |
| `tests/test_mcp_server.py` | Юнит-тесты для MCP сервера |

## Building and Running

### Запуск всех сервисов

```bash
# Windows (Git Bash или WSL)
./start.sh

# Или вручную через Docker Compose
docker-compose up --build -d
```

### Остановка сервисов

```bash
./stop.sh
# или
docker-compose down
```

### Режимы запуска

```bash
# Production режим (без inspector)
docker-compose up -d

# Development режим (с MCP Inspector)
docker-compose --profile dev up -d
```

### Доступные сервисы после запуска

- **Loader (Streamlit)**: http://localhost:8501
- **Embedding Service**: http://localhost:5000
- **Qdrant Dashboard**: http://localhost:6333/dashboard
- **MCP Server**: http://localhost:8001/mcp
- **MCP Inspector**: http://localhost:6274 (dev profile)
- **Qdrant Web UI**: http://localhost:8502

## Development Commands

### Python (mcp/, loader/, embeddings/)

```bash
# Установка зависимостей
pip install -r mcp/requirements.txt
pip install -r embeddings/requirements.txt
pip install -r loader/requirements.txt

# Тестирование
pytest tests/                          # Запуск всех тестов
pytest tests/test_mcp_server.py -v     # Конкретный файл тестов
pytest -k "test_name"                  # Тест по имени
pytest --cov=mcp                       # С покрытием кода
pytest -x                              # Остановка на первой ошибке

# Code formatting и линтинг
black mcp/ loader/ embeddings/         # Форматирование (88 символов)
isort mcp/ loader/ embeddings/         # Сортировка импортов
flake8 mcp/ loader/ embeddings/        # Линтинг
mypy mcp/ loader/ embeddings/          # Проверка типов

# Запуск отдельных серверов
python mcp/mcp_server.py               # MCP сервер
uvicorn embeddings.embedding_service:app --host 0.0.0.0 --port 5000  # Embeddings
streamlit run loader/loader.py         # Loader UI
```

### TypeScript/JavaScript (inspector/)

```bash
cd inspector

# Build
npm run build              # Build all packages
npm run build-client       # React frontend only
npm run build-server       # Express backend only
npm run build-cli          # CLI tool only

# Development
npm run dev                # Unix/Mac dev mode
npm run dev:windows        # Windows dev mode

# Testing
npm run test               # Run all tests + prettier check
cd client && npm run test:watch              # Watch mode
npx jest --config jest.config.cjs src/components/MyComponent.test.tsx  # Single test

# Linting and formatting
npm run lint               # ESLint + Prettier check
npm run prettier-fix       # Auto-format code
npm run prettier-check     # Check formatting only
```

### Docker

```bash
# Запуск всех сервисов
docker-compose up --build -d

# Просмотр логов
docker-compose logs -f mcp-server
docker-compose logs -f embedding-service
docker-compose logs -f loader

# Мониторинг ресурсов
docker stats --no-stream

# Остановка
docker-compose down
```

## Configuration

### Environment Variables (.env)

Создайте файл `.env` в корневой директории:

```bash
# Qdrant
QDRANT_HOST=localhost
QDRANT_PORT=6333
COLLECTION_NAME=1c_rag

# Embedding Service
EMBEDDING_SERVICE_URL=http://localhost:5000

# MCP Server
SERVER_PORT=8001
TRANSPORT_TYPE=streamable-http

# Loader
ROW_BATCH_SIZE=500
EMBEDDING_BATCH_SIZE=128

# Дополнительно
PREFETCH_LIMIT_MULTIPLIER=3
DEFAULT_SEARCH_LIMIT=5
EMBEDDING_REQUEST_TIMEOUT=10
HEALTH_CHECK_TIMEOUT=5
```

### MCP Tools Configuration

#### VSCode Copilot (`.vscode/mcp.json`)

```json
{
  "servers": {
    "my-1c-mcp-server": {
      "headers": {
        "x-collection-name": "1c_rag"
      },
      "url": "http://localhost:8001/mcp/sse"
    }
  }
}
```

#### Cursor (`.cursor/mcp.json`)

```json
{
  "servers": {
    "my-1c-mcp-server": {
      "headers": {
        "x-collection-name": "1c_rag"
      },
      "url": "http://localhost:8001/mcp"
    }
  }
}
```

## Code Style Guidelines

### Python

**Naming Conventions:**
- `snake_case` — переменные, функции, методы, модули
- `PascalCase` — классы, Pydantic модели
- `UPPER_SNAKE_CASE` — константы, переменные окружения

**Type Hints:**
- Используйте аннотации типов для параметров функций и возвращаемых значений
- `Optional[Type]` для nullable значений
- Pydantic v2 модели для валидации данных

**Async Code:**
- `async/await` для I/O операций
- Предпочитайте `httpx` вместо `requests` для async HTTP
- `torch.no_grad()` в embedding сервисе для экономии RAM

**Error Handling:**
```python
try:
    result = await process_data()
except SpecificException as e:
    logger.error(f"Processing failed: {e}")
    raise CustomException("Processing error") from e
```

**Formatting:**
- Line length: 88 символов (black default)
- Двойные кавычки для строк
- Trailing commas в многострочных структурах

### TypeScript/JavaScript (inspector/)

**Naming Conventions:**
- `camelCase` — переменные, функции, методы
- `PascalCase` — компоненты, типы, интерфейсы, enum, классы
- `kebab-case` — имена файлов, директорий

**Module System:**
- ES modules (`import`/`export`) — NOT CommonJS
- Type: `"module"` в package.json

**React:**
- Функциональные компоненты с hooks
- Single responsibility principle
- Tailwind CSS для стилизации

**Error Handling:**
```typescript
try {
  const result = await fetchData();
  return result;
} catch (error) {
  console.error('Failed to fetch data:', error);
  throw new Error('Unable to load data');
}
```

## Testing Best Practices

1. **Пишите тесты для критических путей** — фокус на бизнес-логике
2. **Мокайте внешние зависимости** (unittest.mock, pytest-mock)
3. **Тестируйте error case'ы**, не только happy paths
4. **Держите тесты независимыми** — без общего состояния
5. **Используйте описательные имена тестов**

### Запуск тестов

```bash
# Python
pytest tests/test_mcp_server.py -v
pytest tests/test_loader.py -v

# TypeScript/JavaScript
cd inspector && npm run test
cd inspector/client && npm run test:watch
```

## MCP Tools

MCP сервер предоставляет 5 инструментов:

| Инструмент | Описание | Пример |
|------------|----------|--------|
| **search_1c_documentation** | Поиск объектов по запросу | `query="Справочник Номенклатура", object_type="Справочник"` |
| **get_collection_info** | Информация о коллекции | `collection_name="1c_rag"` |
| **get_object_types** | Список типов объектов | — |
| **list_collections** | Все коллекции Qdrant | — |
| **health_check_detailed** | Диагностика компонентов | — |

📖 **[Полная документация по инструментам →](mcp/TOOLS.md)**

## Optimization

### Потребление ресурсов (после оптимизации)

| Ресурс | До | После | Экономия |
|--------|-----|-------|----------|
| **RAM** | 2.6-4.4 GB | 1.8-3.0 GB | ~35% |
| **CPU** | 45-65% | 35-50% | ~25% |
| **Контейнеры** | 6 | 5 | -1 |

### Ключевые оптимизации

- ✅ Лимиты памяти для Docker-контейнеров
- ✅ Кэширование эмбеддингов (LRU, 1000 запросов)
- ✅ HTTP Session pooling
- ✅ `torch.no_grad()` в embedding-сервисе
- ✅ Уменьшенные батчи загрузки (500/128)

📖 **[Полное руководство по оптимизации →](OPTIMIZATION.md)**

## Troubleshooting

### OOM ошибки (Out of Memory)

1. Уменьшите лимиты памяти в docker-compose.yml
2. Отключите mcp-inspector в production
3. Используйте более легкую модель эмбеддингов

### Медленная векторизация

1. Увеличьте `EMBEDDING_BATCH_SIZE` до 64-128
2. Рассмотрите GPU для embedding сервиса

### Высокий Disk I/O

1. Проверьте размер qdrant_storage
2. Используйте SSD для хранилища

### Vmmem потребляет много RAM (WSL2/Windows)

Создайте файл `%USERPROFILE%\.wslconfig`:

```ini
[wsl2]
memory=4GB
processors=4
swap=2GB
pageReporting=true
```

Затем перезапустите WSL: `wsl --shutdown`

## Links

- [Infostart Article](https://infostart.ru/1c/articles/2605838)
- [YouTube Demo](http://www.youtube.com/watch?v=74kYcK6bvGk)
- [MCP Protocol](https://modelcontextprotocol.io/)
- [Qdrant Documentation](https://qdrant.tech/documentation/)
