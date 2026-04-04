"""
Скрипт для просмотра данных в Qdrant

Использование:
    python view_qdrant_data.py

Или с параметрами:
    python view_qdrant_data.py --collection 1c_rag --limit 5
"""

import argparse
import json
from qdrant_client import QdrantClient


def view_collections(host="localhost", port=6333):
    """Показать список всех коллекций"""
    client = QdrantClient(host=host, port=port)
    
    print("=" * 60)
    print("📦 КОЛЛЕКЦИИ В QDRANT")
    print("=" * 60)
    
    collections = client.get_collections()
    
    if not collections.collections:
        print("❌ Коллекции не найдены")
        return
    
    for coll in collections.collections:
        print(f"\n✅ Коллекция: {coll.name}")
        
        # Получаем детальную информацию
        coll_info = client.get_collection(coll.name)
        print(f"   Количество объектов: {coll_info.points_count:,}")
        print(f"   Статус: {coll_info.status}")
        
        # Информация о векторах
        vectors_config = coll_info.config.params.vectors
        if isinstance(vectors_config, dict):
            print(f"   Векторы (мультивектор):")
            for vec_name, vec_config in vectors_config.items():
                print(f"      • {vec_name}: {vec_config.size} dim, {vec_config.distance}")
        else:
            print(f"   Векторы: {vectors_config.size} dim, {vectors_config.distance}")


def view_collection_points(collection_name, host="localhost", port=6333, limit=5):
    """Показать записи из коллекции"""
    client = QdrantClient(host=host, port=port)
    
    print("=" * 60)
    print(f"📄 ЗАПИСИ ИЗ КОЛЛЕКЦИИ '{collection_name}'")
    print(f"Показано: {limit} записей")
    print("=" * 60)
    
    # Проверяем существование коллекции
    if not client.collection_exists(collection_name):
        print(f"❌ Коллекция '{collection_name}' не найдена")
        return
    
    # Получаем записи
    records, next_offset = client.scroll(
        collection_name=collection_name,
        limit=limit,
        with_payload=True,
        with_vectors=False
    )
    
    if not records:
        print("❌ Записей не найдено")
        return
    
    for i, record in enumerate(records, 1):
        print(f"\n{'='*60}")
        print(f"📌 Запись #{i}")
        print(f"{'='*60}")
        print(f"ID: {record.id}")
        print(f"Score: {record.score}" if record.score else "Score: N/A")
        
        payload = record.payload or {}
        
        # Показываем основные поля
        print("\n📋 Метаданные:")
        for key, value in payload.items():
            if key == "doc":
                # Обрезаем длинный текст
                doc_preview = value[:200] + "..." if len(value) > 200 else value
                print(f"   {key}: {doc_preview}")
            else:
                print(f"   {key}: {value}")


def view_statistics(collection_name, host="localhost", port=6333):
    """Показать статистику коллекции"""
    client = QdrantClient(host=host, port=port)
    
    print("=" * 60)
    print(f"📊 СТАТИСТИКА КОЛЛЕКЦИИ '{collection_name}'")
    print("=" * 60)
    
    if not client.collection_exists(collection_name):
        print(f"❌ Коллекция '{collection_name}' не найдена")
        return
    
    coll_info = client.get_collection(collection_name)
    
    print(f"\nКоличество объектов: {coll_info.points_count:,}")
    print(f"Статус: {coll_info.status}")
    print(f"Сегментов: {coll_info.segments_count}")
    
    # Получаем информацию о векторах
    vectors_config = coll_info.config.params.vectors
    if isinstance(vectors_config, dict):
        print(f"\nВекторы (мультивектор):")
        for vec_name, vec_config in vectors_config.items():
            print(f"   • {vec_name}:")
            print(f"      - Размерность: {vec_config.size}")
            print(f"      - Расстояние: {vec_config.distance}")
            print(f"      - На диске: {vec_config.on_disk}")
    else:
        print(f"\nВекторы:")
        print(f"   - Размерность: {vectors_config.size}")
        print(f"   - Расстояние: {vectors_config.distance}")
    
    # Получаем уникальные значения object_type
    records, _ = client.scroll(
        collection_name=collection_name,
        limit=1000,
        with_payload=["object_type"],
        with_vectors=False
    )
    
    type_counts = {}
    for record in records:
        if record.payload:
            obj_type = record.payload.get("object_type", "Unknown")
            type_counts[obj_type] = type_counts.get(obj_type, 0) + 1
    
    print(f"\n📊 Типы объектов (из первых 1000 записей):")
    for obj_type, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True)[:10]:
        print(f"   • {obj_type}: {count:,} шт.")


def search_test(collection_name, query, host="localhost", port=6333):
    """Тестовый поиск"""
    client = QdrantClient(host=host, port=port)
    
    print("=" * 60)
    print(f"🔍 ПОИСК ПО ЗАПРОСУ: '{query}'")
    print("=" * 60)
    
    if not client.collection_exists(collection_name):
        print(f"❌ Коллекция '{collection_name}' не найдена")
        return
    
    # Для поиска нужен эмбеддинг, поэтому просто покажем пример
    print("\n⚠️  Для поиска требуется эмбеддинг запроса.")
    print("Используйте MCP инструмент search_1c_documentation или search_pdf_docs")
    print("\nПример:")
    print(f"  search_1c_documentation(query=\"{query}\")")
    print(f"  search_pdf_docs(query=\"{query}\")")


def main():
    parser = argparse.ArgumentParser(
        description="Просмотр данных в Qdrant"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="localhost",
        help="Хост Qdrant (по умолчанию: localhost)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=6333,
        help="Порт Qdrant (по умолчанию: 6333)"
    )
    parser.add_argument(
        "--collection",
        type=str,
        default="1c_rag",
        help="Имя коллекции (по умолчанию: 1c_rag)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Количество записей для показа (по умолчанию: 5)"
    )
    parser.add_argument(
        "--action",
        type=str,
        choices=["collections", "points", "stats", "search"],
        default="collections",
        help="Действие: collections, points, stats, search"
    )
    parser.add_argument(
        "--query",
        type=str,
        default="",
        help="Поисковый запрос (для action=search)"
    )
    
    args = parser.parse_args()
    
    if args.action == "collections":
        view_collections(args.host, args.port)
    elif args.action == "points":
        view_collection_points(args.collection, args.host, args.port, args.limit)
    elif args.action == "stats":
        view_statistics(args.collection, args.host, args.port)
    elif args.action == "search":
        search_test(args.collection, args.query, args.host, args.port)


if __name__ == "__main__":
    main()
