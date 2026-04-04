"""MCP инструменты поиска в документации 1С"""

import logging
from typing import Optional

from fastmcp.server.dependencies import get_http_headers

from common.exceptions import SearchError
from config import COLLECTION_NAME, DEFAULT_SEARCH_LIMIT
from services.embedding import get_query_embedding
from services.qdrant import qdrant_service
from utils.formatters import format_search_results

logger = logging.getLogger(__name__)


def rag_search(
    query: str,
    collection_name: str,
    object_type: Optional[str] = None,
    limit: int = DEFAULT_SEARCH_LIMIT,
    use_multivector: bool = True,
) -> list[dict]:
    """Выполнение RAG-поиска в документации 1С с поддержкой мультивекторного поиска"""
    try:
        query_embedding = get_query_embedding(query)

        return qdrant_service.rag_search(
            query_embedding=query_embedding,
            collection_name=collection_name,
            object_type=object_type,
            limit=limit,
            use_multivector=use_multivector,
        )
    except Exception as e:
        raise SearchError(f"Ошибка поиска в документации: {str(e)}")


def search_1c_documentation(
    query: str,
    object_type: Optional[str] = None,
    limit: int = DEFAULT_SEARCH_LIMIT,
) -> str:
    """Поиск описания объектов конфигурации 1С Предприятие 8 в документации."""
    try:
        headers = get_http_headers()
        collection_name = headers.get("x-collection-name") or COLLECTION_NAME

        logger.info(
            f"Поиск по запросу: '{query}', коллекция: {collection_name}, тип: {object_type}"
        )

        if not qdrant_service.client.collection_exists(collection_name):
            logger.warning(f"Коллекция '{collection_name}' не существует")
            return f"Ошибка: коллекция '{collection_name}' не существует в Qdrant."

        use_multivector = True
        results = rag_search(query, collection_name, object_type, limit, use_multivector)

        logger.info(f"Найдено результатов: {len(results)}")

        filter_text = f" по типу '{object_type}'" if object_type else ""
        search_type = "мультивекторный (RRF)" if use_multivector else "обычный"
        return format_search_results(results, query, collection_name, search_type, filter_text)

    except Exception as e:
        logger.error(f"Ошибка при поиске в документации 1С: {e}")
        return f"Ошибка при поиске в документации 1С: {str(e)}"
