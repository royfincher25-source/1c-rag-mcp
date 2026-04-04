# Common module for 1C RAG MCP
"""
Shared utilities and configuration for 1C RAG MCP services.

This package provides:
- Configuration management (config.py)
- Common exception classes (exceptions.py)
"""

from .config import (COLLECTION_NAME, DEFAULT_SEARCH_LIMIT,
                     EMBEDDING_BATCH_SIZE, EMBEDDING_REQUEST_TIMEOUT,
                     EMBEDDING_SERVICE_URL, FRIENDLY_NAME_VECTOR,
                     HEALTH_CHECK_TIMEOUT, MAX_SEARCH_LIMIT, MIN_SEARCH_LIMIT,
                     OBJECT_NAME_VECTOR, PREFETCH_LIMIT_MULTIPLIER,
                     QDRANT_HOST, QDRANT_PORT, ROW_BATCH_SIZE, SERVER_HOST,
                     SERVER_NAME, SERVER_PORT, TRANSPORT_TYPE,
                     get_config_summary, logger)
from .exceptions import (ConfigurationError, DataValidationError,
                         EmbeddingServiceError, MCP1CError, QdrantError,
                         SearchError)
from .mcp_exceptions import (
    CollectionNotFoundError,
    EmbeddingServiceError as MCPEmbeddingServiceError,
    MCPError,
    QdrantError as MCPQdrantError,
    SearchError as MCPSearchError,
    ValidationError,
)

__all__ = [
    # Configuration
    "QDRANT_HOST",
    "QDRANT_PORT",
    "COLLECTION_NAME",
    "EMBEDDING_SERVICE_URL",
    "SERVER_NAME",
    "SERVER_HOST",
    "SERVER_PORT",
    "DEFAULT_SEARCH_LIMIT",
    "MAX_SEARCH_LIMIT",
    "MIN_SEARCH_LIMIT",
    "EMBEDDING_REQUEST_TIMEOUT",
    "HEALTH_CHECK_TIMEOUT",
    "TRANSPORT_TYPE",
    "OBJECT_NAME_VECTOR",
    "FRIENDLY_NAME_VECTOR",
    "PREFETCH_LIMIT_MULTIPLIER",
    "ROW_BATCH_SIZE",
    "EMBEDDING_BATCH_SIZE",
    "get_config_summary",
    "logger",
    # Exceptions
    "MCP1CError",
    "ConfigurationError",
    "EmbeddingServiceError",
    "SearchError",
    "QdrantError",
    "DataValidationError",
    # MCP structured errors
    "MCPError",
    "CollectionNotFoundError",
    "MCPEmbeddingServiceError",
    "MCPQdrantError",
    "MCPSearchError",
    "ValidationError",
]
