"""
Скрипт для поиска в коллекции Qdrant 1c_doc
"""

import requests
import json

# Получаем эмбеддинг для запроса
query = "Последовательность событий при записи элемента справочника из формы элемента"
print(f"🔍 Поиск: {query}\n")

embedding_response = requests.post(
    "http://localhost:5000/embed",
    json={"texts": [query], "task": "retrieval.query"}
)
embedding = embedding_response.json()["embeddings"][0]

# Выполняем поиск в Qdrant
search_response = requests.post(
    "http://localhost:6333/collections/1c_doc/query",
    json={
        "limit": 5,
        "with_payload": True,
        "vector": embedding
    }
)

results = search_response.json()["result"]["points"]

print(f"📊 Найдено результатов: {len(results)}\n")
print("=" * 80)

for i, result in enumerate(results, 1):
    payload = result["payload"]
    score = result["score"]
    
    print(f"\n📌 Результат {i} (релевантность: {score:.3f})")
    print(f"   Источник: {payload.get('source_file', 'Н/Д')}")
    print(f"   Глава: {payload.get('chapter', 'Н/Д')}")
    print(f"   Страницы: {payload.get('page_start', 'Н/Д')} - {payload.get('page_end', 'Н/Д')}")
    print(f"   Тип: {payload.get('object_type', 'Н/Д')}")
    print(f"\n   Содержимое:")
    doc = payload.get('doc', '')
    # Показываем первые 500 символов
    print(f"   {doc[:500]}...")
    print("   " + "-" * 80)
