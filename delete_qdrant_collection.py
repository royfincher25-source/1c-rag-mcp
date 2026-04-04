"""
Скрипт для удаления коллекции из Qdrant

Использование:
    python delete_qdrant_collection.py --collection 1c_doc

Или с подтверждением:
    python delete_qdrant_collection.py --collection 1c_doc --yes
"""

import argparse
import sys
from qdrant_client import QdrantClient


def delete_collection(
    collection_name: str,
    host: str = "localhost",
    port: int = 6333,
    skip_confirmation: bool = False
) -> bool:
    """
    Удаляет коллекцию из Qdrant
    
    Args:
        collection_name: Имя коллекции для удаления
        host: Хост Qdrant
        port: Порт Qdrant
        skip_confirmation: Пропустить подтверждение
    
    Returns:
        True если успешно, False иначе
    """
    try:
        client = QdrantClient(host=host, port=port)
        
        # Проверяем существование коллекции
        if not client.collection_exists(collection_name):
            print(f"❌ Коллекция '{collection_name}' не найдена")
            return False
        
        # Получаем информацию о коллекции
        coll_info = client.get_collection(collection_name)
        print("=" * 60)
        print(f"🗑️  УДАЛЕНИЕ КОЛЛЕКЦИИ")
        print("=" * 60)
        print(f"Коллекция: {collection_name}")
        print(f"Количество объектов: {coll_info.points_count:,}")
        print(f"Статус: {coll_info.status}")
        print("=" * 60)
        
        # Запрашиваем подтверждение
        if not skip_confirmation:
            confirm = input(f"\n⚠️  Вы уверены, что хотите удалить коллекцию '{collection_name}'? (y/N): ")
            if confirm.lower() != 'y':
                print("❌ Удаление отменено")
                return False
        
        # Удаляем коллекцию
        print(f"\n🗑️  Удаление коллекции '{collection_name}'...")
        client.delete_collection(collection_name)
        
        # Проверяем что удалена
        if not client.collection_exists(collection_name):
            print(f"✅ Коллекция '{collection_name}' успешно удалена")
            return True
        else:
            print(f"❌ Ошибка: коллекция всё ещё существует")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка удаления: {e}")
        return False


def list_collections(host: str = "localhost", port: int = 6333):
    """Показать список коллекций"""
    client = QdrantClient(host=host, port=port)
    collections = client.get_collections()
    
    print("=" * 60)
    print("📦 КОЛЛЕКЦИИ В QDRANT")
    print("=" * 60)
    
    if not collections.collections:
        print("❌ Коллекции не найдены")
        return
    
    for coll in collections.collections:
        coll_info = client.get_collection(coll.name)
        print(f"\n✅ {coll.name}")
        print(f"   Объектов: {coll_info.points_count:,}")
        print(f"   Статус: {coll_info.status}")


def main():
    parser = argparse.ArgumentParser(
        description="Удаление коллекции из Qdrant"
    )
    parser.add_argument(
        "--collection",
        type=str,
        required=True,
        help="Имя коллекции для удаления"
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
        "--yes", "-y",
        action="store_true",
        help="Пропустить подтверждение удаления"
    )
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="Показать список коллекций"
    )
    
    args = parser.parse_args()
    
    if args.list:
        list_collections(args.host, args.port)
        return
    
    success = delete_collection(
        args.collection,
        args.host,
        args.port,
        args.yes
    )
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
