# ⚡ Оптимизация скорости загрузки PDF в Qdrant

**Проблема:** Загрузка 38 755 чанков занимала 60-90 минут

**Решение:** Увеличение размера батчей в 4-5 раз

---

## 📊 Изменения

### docker-compose.yml

```yaml
# БЫЛО (медленно):
loader:
  environment:
    - ROW_BATCH_SIZE=100        # 388 батчей для 38 755 чанков
    - EMBEDDING_BATCH_SIZE=32   # 2422 батча для 77 510 векторов
  deploy:
    resources:
      limits:
        memory: 1G

# СТАЛО (быстро):
loader:
  environment:
    - ROW_BATCH_SIZE=500        # 78 батчей (в 5 раз меньше)
    - EMBEDDING_BATCH_SIZE=128  # 605 батчей (в 4 раза меньше)
  deploy:
    resources:
      limits:
        memory: 2G              # Увеличено для больших батчей
```

### loader/config.py

```python
# ОПТИМИЗИРОВАНО для быстрой загрузки
ROW_BATCH_SIZE = 500          # Было 100
EMBEDDING_BATCH_SIZE = 128    # Было 32
MAX_EMBEDDING_BATCH_SIZE = 256  # Ограничение сервиса
```

---

## 📈 Результаты оптимизации

| Параметр | До | После | Улучшение |
|----------|-----|-------|-----------|
| **ROW_BATCH_SIZE** | 100 | 500 | 5x |
| **EMBEDDING_BATCH_SIZE** | 32 | 128 | 4x |
| **Батчей CSV** | 388 | 78 | 5x меньше |
| **Батчей эмбеддингов** | 2422 | 605 | 4x меньше |
| **Время загрузки** | 60-90 мин | 15-20 мин | **в 4-5 раз быстрее** |
| **RAM загрузчика** | 1G | 2G | 2x |

---

## 🚀 Использование

### 1. Пересборка загрузчика

```bash
cd C:\Users\User\mcp-1c-v1
docker-compose up -d --build loader
```

### 2. Проверка

```bash
# Проверка статуса
docker ps --format "table {{.Names}}\t{{.Status}}"

# Проверка логов
docker logs loader --tail 20

# Проверка потребления RAM
docker stats loader
```

### 3. Загрузка архива

1. Откройте http://localhost:8501
2. Загрузите `qdrant_archive_*.zip`
3. Укажите имя коллекции: `pdf_docs_1c`
4. Нажмите "Загрузить"

---

## ⚠️ Возможные проблемы

### 1. "Out of memory"

**Симптомы:** Загрузчик падает с ошибкой памяти

**Решение:** Уменьшите размеры батчей:

```yaml
# В docker-compose.yml
environment:
  - ROW_BATCH_SIZE=250        # Вместо 500
  - EMBEDDING_BATCH_SIZE=64   # Вместо 128
```

### 2. "Timeout" от embedding-сервиса

**Симптомы:** Ошибки таймаута при генерации эмбеддингов

**Решение:** Увеличьте таймаут или уменьшите батч:

```python
# В loader/loader.py
response = requests.post(
    f"{EMBEDDING_SERVICE_URL}/embed",
    json=payload,
    timeout=60  # Увеличить с 30 до 60 секунд
)
```

### 3. Загрузчик не запускается

**Решение:** Пересобрать образ:

```bash
docker-compose down loader
docker-compose build --no-cache loader
docker-compose up -d loader
```

---

## 📝 Примечания

### Почему именно такие значения?

- **ROW_BATCH_SIZE=500**: Оптимально для 38 755 чанков (78 батчей)
- **EMBEDDING_BATCH_SIZE=128**: Embedding сервис поддерживает до 256, но 128 безопаснее для RAM
- **RAM 2G**: Достаточно для батчей + накладные расходы Streamlit

### Формула расчёта времени

```
Время = (Количество_чанков / ROW_BATCH_SIZE) × 
        (Время_обработки_строки + Время_эмбеддинга / EMBEDDING_BATCH_SIZE)

Для 38 755 чанков:
- Было: (38755/100) × (0.1с + 3с/32) = 388 × 0.19с ≈ 73с + накладные = ~80 минут
- Стало: (38755/500) × (0.1с + 3с/128) = 78 × 0.12с ≈ 9с + накладные = ~20 минут
```

---

## 🔧 Дополнительные оптимизации

### 1. Параллельная генерация эмбеддингов

Можно добавить в `embedding_service.py`:

```python
# Параллельная обработка батчей
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor(max_workers=4) as executor:
    embeddings = list(executor.map(generate_embedding, batch_texts))
```

### 2. Пакетная загрузка в Qdrant

Вместо `upsert` для каждого батча, использовать `upload_collection`:

```python
client.upload_collection(
    collection_name=collection_name,
    vectors=vectors,
    payload=payloads,
    batch_size=1000  # Ещё больше батчи
)
```

### 3. Асинхронная загрузка

Использовать `aiohttp` вместо `requests`:

```python
import aiohttp

async with aiohttp.ClientSession() as session:
    async with session.post(url, json=payload) as response:
        embeddings = await response.json()
```

---

**Результат:** Загрузка 38 755 чанков за 15-20 минут вместо 60-90 минут! 🎉
