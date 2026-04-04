"""MCP Resources — доступ к документации объектов"""

import logging
from typing import Optional

from fastmcp.server.dependencies import get_http_headers

from config import COLLECTION_NAME
from services.qdrant import qdrant_service

logger = logging.getLogger(__name__)


def get_documentation_resource(object_name: str, collection_name: Optional[str] = None) -> str:
    """Получить полную документацию объекта по имени.

    Это ресурс MCP — клиенты могут читать документацию напрямую.
    """
    try:
        headers = get_http_headers()
        collection = collection_name or headers.get("x-collection-name") or COLLECTION_NAME

        if not qdrant_service.client.collection_exists(collection):
            return f"Ошибка: коллекция '{collection}' не существует."

        # Ищем объект по точному имени
        from qdrant_client.models import Filter

        query_filter = Filter(
            must=[{"key": "object_name", "match": {"value": object_name}}]
        )

        results = qdrant_service.client.scroll(
            collection_name=collection,
            limit=1,
            query_filter=query_filter,
            with_payload=["object_name", "object_type", "doc"],
            with_vectors=False,
        )

        if not results[0]:
            return f"Объект '{object_name}' не найден в коллекции '{collection}'."

        record = results[0][0]
        payload = record.payload or {}

        return (
            f"Объект: {payload.get('object_name', 'Н/Д')}\n"
            f"Тип: {payload.get('object_type', 'Н/Д')}\n\n"
            f"{payload.get('doc', 'Документация отсутствует.')}"
        )

    except Exception as e:
        logger.error(f"Ошибка получения ресурса документации: {e}")
        return f"Ошибка: {str(e)}"
