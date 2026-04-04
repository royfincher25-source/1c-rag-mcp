"""MCP административные инструменты"""

import logging
from typing import Any, Dict, List, Optional

import requests
from fastmcp.server.dependencies import get_http_headers

from config import (
    COLLECTION_NAME,
    EMBEDDING_SERVICE_URL,
    HEALTH_CHECK_TIMEOUT,
    OBJECT_TYPE_SCROLL_LIMIT,
)
from services.qdrant import qdrant_service
from utils.formatters import (
    format_collection_info,
    format_collections_list,
    format_health_check,
    format_object_types,
)

logger = logging.getLogger(__name__)


def get_collection_info(collection_name: Optional[str] = None) -> str:
    """Получение информации о коллекции в Qdrant: количество объектов, типы векторов."""
    try:
        headers = get_http_headers()
        collection = collection_name or headers.get("x-collection-name") or COLLECTION_NAME

        if not qdrant_service.client.collection_exists(collection):
            return f"Ошибка: коллекция '{collection}' не существует в Qdrant."

        collection_info = qdrant_service.client.get_collection(collection)
        return format_collection_info(collection, collection_info)

    except Exception as e:
        return f"Ошибка получения информации о коллекции: {str(e)}"


def get_object_types(collection_name: Optional[str] = None) -> str:
    """Получение списка типов объектов конфигурации 1С, доступных в коллекции."""
    try:
        headers = get_http_headers()
        collection = collection_name or headers.get("x-collection-name") or COLLECTION_NAME

        if not qdrant_service.client.collection_exists(collection):
            return f"Ошибка: коллекция '{collection}' не существует в Qdrant."

        all_records = []
        offset = None
        limit = OBJECT_TYPE_SCROLL_LIMIT

        while True:
            records, next_offset = qdrant_service.client.scroll(
                collection_name=collection,
                limit=limit,
                offset=offset,
                with_payload=["object_type"],
                with_vectors=False,
            )
            all_records.extend(records)
            offset = next_offset
            if next_offset is None or len(records) < limit:
                break

        type_counts: Dict[str, int] = {}
        for record in all_records:
            object_type = record.payload.get("object_type", "Неизвестный")
            type_counts[object_type] = type_counts.get(object_type, 0) + 1

        total_objects = sum(type_counts.values())
        return format_object_types(type_counts, total_objects, limit)

    except Exception as e:
        logger.error(f"Ошибка получения типов объектов: {e}")
        return f"Ошибка получения типов объектов: {str(e)}"


def list_collections() -> str:
    """Получение списка всех доступных коллекций в Qdrant."""
    try:
        collections = qdrant_service.client.get_collections()

        if not collections.collections:
            return "В Qdrant нет доступных коллекций."

        result = []
        for coll in collections.collections:
            try:
                coll_info = qdrant_service.client.get_collection(coll.name)
                vectors_config = coll_info.config.params.vectors

                if isinstance(vectors_config, dict):
                    vector_names = ", ".join(vectors_config.keys())
                    vector_info = f"мультивектор: {vector_names}"
                else:
                    vector_info = f"{vectors_config.size} dim"

                result.append({
                    "name": coll.name,
                    "points_count": coll_info.points_count,
                    "vector_info": vector_info,
                })
            except Exception as e:
                result.append({
                    "name": coll.name,
                    "points_count": 0,
                    "vector_info": f"ошибка: {e}",
                })

        return format_collections_list(result, COLLECTION_NAME)

    except Exception as e:
        return f"Ошибка получения списка коллекций: {str(e)}"


def health_check_detailed() -> str:
    """Расширенная проверка здоровья всех компонентов системы."""
    try:
        overall_status = "healthy"

        # 1. Проверка Qdrant
        qdrant_status = "OK"
        qdrant_details: List[str] = []
        try:
            collections = qdrant_service.client.get_collections()
            qdrant_details.append(f"Коллекций: {len(collections.collections)}")

            for coll in collections.collections:
                coll_info = qdrant_service.client.get_collection(coll.name)
                qdrant_details.append(
                    f"  - {coll.name}: {coll_info.points_count} объектов"
                )
        except Exception as e:
            qdrant_status = "UNAVAILABLE"
            overall_status = "unhealthy"
            qdrant_details.append(f"Ошибка: {str(e)}")

        # 2. Проверка Embedding сервиса
        embedding_status = "OK"
        embedding_details: List[str] = []
        try:
            from services.embedding import get_http_session

            session = get_http_session()
            response = session.get(
                f"{EMBEDDING_SERVICE_URL}/health", timeout=HEALTH_CHECK_TIMEOUT
            )
            if response.status_code == 200:
                health_data = response.json()
                embedding_details.append(f"Статус: {health_data.get('status', 'unknown')}")
                embedding_details.append(f"Модель: {health_data.get('model', 'unknown')}")
            else:
                embedding_status = "UNAVAILABLE"
                overall_status = "degraded"
                embedding_details.append(f"HTTP статус: {response.status_code}")
        except requests.RequestException as e:
            embedding_status = "UNAVAILABLE"
            overall_status = "degraded"
            embedding_details.append(f"Ошибка подключения: {str(e)}")

        # 3. Проверка коллекций
        try:
            collections = qdrant_service.client.get_collections()
            coll_list = []
            if collections.collections:
                for coll in collections.collections:
                    coll_info = qdrant_service.client.get_collection(coll.name)
                    coll_list.append({
                        "name": coll.name,
                        "points_count": coll_info.points_count,
                    })
        except Exception:
            coll_list = []

        return format_health_check(
            qdrant_status=qdrant_status,
            qdrant_details=qdrant_details,
            embedding_status=embedding_status,
            embedding_details=embedding_details,
            collections=coll_list,
            overall_status=overall_status,
            default_collection=COLLECTION_NAME,
            embedding_service_url=EMBEDDING_SERVICE_URL,
        )

    except Exception as e:
        return f"Ошибка проверки здоровья: {str(e)}"
