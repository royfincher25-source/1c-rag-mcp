"""MCP инструменты"""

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
from tools.search import rag_search, search_1c_documentation

__all__ = [
    "search_1c_documentation",
    "rag_search",
    "get_collection_info",
    "get_object_types",
    "list_collections",
    "health_check_detailed",
    "search_pdf_docs",
    "search_cross_reference",
    "get_pdf_metadata",
]
