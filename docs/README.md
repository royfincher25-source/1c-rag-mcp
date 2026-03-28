# Документация проекта 1C RAG MCP

Этот файл содержит ссылки на всю документацию проекта.

## 📚 Основная документация

| Документ | Описание |
|----------|----------|
| **[README.md](../README.md)** | Главная страница документации, быстрый старт |
| **[mcp/TOOLS.md](../mcp/TOOLS.md)** | Полное описание 5 MCP-инструментов с примерами |
| **[mcp/MULTIVECTOR_SEARCH.md](../mcp/MULTIVECTOR_SEARCH.md)** | Мультивекторный поиск с RRF |
| **[OPTIMIZATION.md](../OPTIMIZATION.md)** | Оптимизация потребления ресурсов |
| **[article/article.md](../article/article.md)** | Статья для Infostart |

## 🛠️ Инструменты MCP

MCP-сервер предоставляет 5 инструментов:

1. **search_1c_documentation** — Поиск объектов конфигурации по запросу
2. **get_collection_info** — Информация о коллекции (кол-во объектов, векторы)
3. **get_object_types** — Список типов объектов с количеством
4. **list_collections** — Список всех доступных коллекций в Qdrant
5. **health_check_detailed** — Расширенная диагностика всех компонентов

📖 **[Полное описание инструментов →](../mcp/TOOLS.md)**

## 🏗️ Архитектура

```
1С → EPF → Loader → Embedding Service → Qdrant
                              ↓
                         MCP Server → MCP Clients
```

### Компоненты

| Компонент | Порт | Назначение |
|-----------|------|------------|
| Qdrant | 6333, 6334 | Векторная база данных |
| Embedding Service | 5000 | Генерация векторных представлений |
| Loader | 8501 | Веб-интерфейс загрузки данных |
| MCP Server | 8001 | RAG-сервер для MCP-клиентов |
| MCP Inspector | 6274, 6277 | Инструмент отладки (dev) |

## ⚡ Оптимизация

После оптимизации (v1.2.0):

| Ресурс | До | После | Экономия |
|--------|-----|-------|----------|
| RAM | 2.6-4.4 GB | 1.8-3.0 GB | ~35% |
| CPU | 45-65% | 35-50% | ~25% |
| Контейнеры | 6 | 5 | -1 |

📖 **[Полное руководство по оптимизации →](../OPTIMIZATION.md)**

## 🔧 Настройка MCP-клиентов

### VSCode Copilot (`.vscode/mcp.json`)

```json
{
  "servers": {
    "my-1c-mcp-server": {
      "headers": { "x-collection-name": "1c_rag" },
      "url": "http://localhost:8001/mcp/sse"
    }
  }
}
```

### Cursor (`.cursor/mcp.json`)

```json
{
  "servers": {
    "my-1c-mcp-server": {
      "headers": { "x-collection-name": "1c_rag" },
      "url": "http://localhost:8001/mcp"
    }
  }
}
```

## 📁 Структура проекта

```
mcp-1c-v1/
├── embeddings/           # Сервис эмбеддингов
├── loader/               # Загрузчик данных (Streamlit)
├── mcp/                  # MCP-сервер
│   ├── TOOLS.md         # Документы по инструментам
│   └── MULTIVECTOR_SEARCH.md
├── common/               # Общие модули
├── inspector/            # MCP Inspector (dev)
├── article/              # Статья и материалы
├── docker-compose.yml    # Конфигурация Docker
├── README.md             # Главная документация
└── OPTIMIZATION.md       # Оптимизация ресурсов
```

## 🔗 Ссылки

- [Infostart](https://infostart.ru/1c/articles/2605838)
- [YouTube](http://www.youtube.com/watch?v=74kYcK6bvGk)
- [MCP Protocol](https://modelcontextprotocol.io/)
- [Qdrant](https://qdrant.tech/documentation/)
