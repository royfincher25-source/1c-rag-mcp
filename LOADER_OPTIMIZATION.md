# 🔧 Оптимизация Loader.py

## 📊 Найденные проблемы

### 1. **Последовательная генерация эмбеддингов** ❌
**Проблема:** Генерация для object_name и friendly_name происходит последовательно
```python
# БЫЛО (2 запроса на батч):
object_name_embeddings = generate_embeddings_batch(object_name_texts, ...)
friendly_name_embeddings = generate_embeddings_batch(friendly_name_texts, ...)
```

**Решение:** Объединить тексты в один запрос
```python
# СТАЛО (1 запрос на батч):
combined_texts = object_name_texts + friendly_name_texts
all_embeddings = generate_embeddings_batch(combined_texts, ...)
object_name_embeddings = all_embeddings[:len(object_name_texts)]
friendly_name_embeddings = all_embeddings[len(object_name_texts):]
```

**Выгода:** Ускорение в **2 раза** на генерации эмбеддингов

---

### 2. **Отсутствие кэширования запросов** ❌
**Проблема:** Одинаковые тексты векторизуются повторно

**Решение:** Добавить LRU кэш для запросов к embedding сервису
```python
from functools import lru_cache
import hashlib

@lru_cache(maxsize=1000)
def get_embedding_cached(text_hash, texts_tuple):
    # ... запрос к сервису
```

**Выгода:** Ускорение для повторяющихся текстов

---

### 3. **Построчное чтение Markdown файлов** ❌
**Проблема:** Каждый файл читается отдельно в цикле
```python
# БЫЛО (N файловых операций на батч):
for _, row in csv_rows.iterrows():
    doc = load_markdown_content(file_name, base_path)  # ← Файловая операция
```

**Решение:** Предварительная загрузка всех файлов
```python
# СТАЛО (пакетное чтение):
def load_all_markdown_files(csv_rows, base_path):
    # Загружаем все файлы одним проходом
    return {file_name: content for file_name, content in ...}
```

**Выгода:** Уменьшение I/O операций в **N раз**

---

### 4. **Отсутствие параллелизма** ❌
**Проблема:** Все операции последовательные

**Решение:** Использовать ThreadPoolExecutor для I/O операций
```python
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor(max_workers=4) as executor:
    markdown_contents = list(executor.map(load_markdown_content, file_paths, base_paths))
```

**Выгода:** Ускорение I/O операций в **2-4 раза**

---

### 5. **Неэффективная загрузка в Qdrant** ❌
**Проблема:** Загрузка по одной записи за раз
```python
# БЫЛО:
client.upsert(collection_name=collection_name, points=points)  # ← Все точки сразу
```

**Решение:** Использовать batch загрузку с оптимальным размером
```python
# СТАЛО:
BATCH_SIZE = 256  # Оптимальный размер батча
for i in range(0, len(points), BATCH_SIZE):
    batch_points = points[i:i + BATCH_SIZE]
    client.upsert(collection_name, batch_points)
```

**Выгода:** Уменьшение накладных расходов сети

---

### 6. **Отсутствие prefetching** ❌
**Проблема:** Чтение файлов происходит синхронно

**Решение:** Предварительная загрузка следующей пачки файлов
```python
# Пока обрабатывается текущий батч, следующий читается асинхронно
```

---

## 📈 Ожидаемые улучшения

| Оптимизация | До | После | Улучшение |
|-------------|-----|-------|-----------|
| **Генерация эмбеддингов** | 2 запроса/батч | 1 запрос/батч | 2x быстрее |
| **Чтение файлов** | Последовательно | Параллельно | 2-4x быстрее |
| **Загрузка в Qdrant** | Все сразу | Батчами по 256 | 1.5x быстрее |
| **Кэширование** | Нет | LRU 1000 | до 10x для повторяющихся текстов |
| **Общее время** | ~20 мин | ~5-7 мин | **3-4x быстрее** |

---

## 🚀 Приоритеты оптимизации

### Критичные (выполнить в первую очередь):
1. ✅ Объединение запросов эмбеддингов (2→1)
2. ✅ Пакетное чтение Markdown файлов
3. ✅ Батчевая загрузка в Qdrant

### Важные (второй этап):
4. Параллельная обработка I/O
5. Кэширование повторяющихся запросов

### Nice to have:
6. Prefetching следующих батчей
7. Progress bar с ETA (estimated time of arrival)

---

## 💡 Дополнительные рекомендации

### A. Использовать async/await для HTTP запросов
```python
import aiohttp

async def generate_embeddings_async(texts):
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload) as response:
            return await response.json()
```

### B. Добавить retry logic
```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential())
def generate_embeddings_with_retry(texts):
    return generate_embeddings_via_service(texts)
```

### C. Мониторинг производительности
```python
import time
from contextlib import contextmanager

@contextmanager
def timing(operation_name):
    start = time.time()
    yield
    elapsed = time.time() - start
    st.write(f"⏱️ {operation_name}: {elapsed:.2f}s")
```

---

**Рекомендация:** Начать с оптимизаций 1-3 (критичные), затем перейти к остальным.
