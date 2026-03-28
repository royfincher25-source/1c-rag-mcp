# Common exceptions module for 1C RAG MCP
# Shared exception classes for mcp, loader, and embeddings services


class MCP1CError(Exception):
    """Base exception for MCP 1C projects"""

    pass


class ConfigurationError(MCP1CError):
    """Exception raised for configuration errors"""

    pass


class EmbeddingServiceError(MCP1CError):
    """Exception raised for embedding service errors"""

    pass


class SearchError(MCP1CError):
    """Exception raised for search errors"""

    pass


class QdrantError(MCP1CError):
    """Exception raised for Qdrant database errors"""

    pass


class DataValidationError(MCP1CError):
    """Exception raised for data validation errors"""

    pass
