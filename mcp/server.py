"""
1C RAG MCP Server — Главный модуль

MCP сервер для работы с документацией 1С Предприятие 8
с использованием RAG и векторной базы данных Qdrant.
"""

import logging

from fastmcp import FastMCP

from config import (
    COLLECTION_NAME,
    SERVER_HOST,
    SERVER_NAME,
    SERVER_PORT,
    TRANSPORT_TYPE,
)
from middleware import SessionIdMiddleware
from tools.admin import (
    get_collection_info,
    get_object_types,
    health_check_detailed,
    list_collections,
)
from tools.pdf_search import (
    get_pdf_metadata,
    search_cross_reference,
    search_pdf_docs,
)
from tools.search import search_1c_documentation
from resources.documentation import get_documentation_resource

logger = logging.getLogger(__name__)

# ─── MCP Server ───
mcp = FastMCP(name=SERVER_NAME)

# ─── Регистрация инструментов ───
mcp.tool(search_1c_documentation)
mcp.tool(get_collection_info)
mcp.tool(get_object_types)
mcp.tool(list_collections)
mcp.tool(health_check_detailed)
mcp.tool(search_pdf_docs)
mcp.tool(search_cross_reference)
mcp.tool(get_pdf_metadata)

# ─── Регистрация ресурсов ───
mcp.resource("docs://{object_name}")(get_documentation_resource)

# ─── Регистрация маршрутов ───
from routes.handlers import health_check, manual_search, root, simple_jsonrpc

mcp.custom_route("/", methods=["GET"])(root)
mcp.custom_route("/health", methods=["GET"])(health_check)
mcp.custom_route("/jsonrpc", methods=["GET", "POST"])(simple_jsonrpc)
mcp.custom_route("/search", methods=["POST"])(manual_search)


def create_app() -> FastMCP:
    """Создать и настроить MCP приложение"""
    return mcp


if __name__ == "__main__":
    mcp.run(
        transport=TRANSPORT_TYPE, host=SERVER_HOST, port=SERVER_PORT, log_level="info"
    )
