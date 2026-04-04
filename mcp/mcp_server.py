"""
1C RAG MCP Server — Backwards Compatibility Shim

Этот файл обеспечивает обратную совместимость со старыми импортами.
Весь код перенесён в модульную структуру:
  - mcp/server.py — основной сервер
  - mcp/tools/ — инструменты
  - mcp/services/ — сервисы (qdrant, embedding)
  - mcp/routes/ — HTTP routes
  - mcp/models/ — Pydantic модели
  - mcp/utils/ — утилиты форматирования
  - mcp/middleware.py — SessionIdMiddleware

Для нового кода используйте импорты из конкретных модулей.
"""

# Re-export для обратной совместимости
from mcp.config import (
    COLLECTION_NAME,
    DEFAULT_SEARCH_LIMIT,
    EMBEDDING_REQUEST_TIMEOUT,
    EMBEDDING_SERVICE_URL,
    FRIENDLY_NAME_VECTOR,
    HEALTH_CHECK_TIMEOUT,
    MAX_SEARCH_LIMIT,
    MIN_SEARCH_LIMIT,
    OBJECT_NAME_VECTOR,
    PREFETCH_LIMIT_MULTIPLIER,
    QDRANT_HOST,
    QDRANT_PORT,
    SERVER_HOST,
    SERVER_NAME,
    SERVER_PORT,
    TRANSPORT_TYPE,
    OBJECT_TYPE_SCROLL_LIMIT,
)
from mcp.middleware import SessionIdMiddleware
from mcp.models.search import SearchRequest
from mcp.server import mcp
from mcp.services.qdrant import qdrant_service
from mcp.tools.admin import (
    get_collection_info,
    get_object_types,
    health_check_detailed,
    list_collections,
)
from mcp.tools.pdf_search import (
    get_pdf_metadata,
    get_pdf_sources,
    search_cross_reference,
    search_pdf_docs,
)
from mcp.tools.search import rag_search, search_1c_documentation
from mcp.utils.formatters import format_search_results
from mcp.resources.documentation import get_documentation_resource

# Backwards-compatible aliases
qdrant_client = qdrant_service.client

__all__ = [
    "mcp",
    "qdrant_client",
    "qdrant_service",
    "SessionIdMiddleware",
    "SearchRequest",
    "search_1c_documentation",
    "get_collection_info",
    "get_object_types",
    "list_collections",
    "health_check_detailed",
    "search_pdf_docs",
    "search_cross_reference",
    "get_pdf_metadata",
    "get_pdf_sources",
    "rag_search",
    "format_search_results",
    "get_documentation_resource",
]

if __name__ == "__main__":
    from mcp.server import mcp as _mcp
    from mcp.config import TRANSPORT_TYPE, SERVER_HOST, SERVER_PORT

    _mcp.run(transport=TRANSPORT_TYPE, host=SERVER_HOST, port=SERVER_PORT, log_level="info")
