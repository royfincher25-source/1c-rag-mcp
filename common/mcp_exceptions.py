"""Исключения для MCP сервера 1C RAG"""

from typing import Any, Dict, Optional


class MCPError(Exception):
    """Базовое исключение для MCP операций.

    Позволяет программно обработать ошибку клиентом через код и сообщение.
    """

    def __init__(
        self,
        message: str,
        code: int = 500,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> Dict[str, Any]:
        """Представление в виде словаря для JSON serialization"""
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                **self.details,
            }
        }


class CollectionNotFoundError(MCPError):
    """Коллекция не найдена"""

    def __init__(self, collection_name: str):
        super().__init__(
            message=f"Коллекция '{collection_name}' не существует в Qdrant.",
            code=404,
            details={"collection_name": collection_name},
        )


class EmbeddingServiceError(MCPError):
    """Ошибка сервиса эмбеддингов"""

    def __init__(self, message: str, original_error: Optional[Exception] = None):
        super().__init__(
            message=f"Ошибка сервиса эмбеддингов: {message}",
            code=503,
            details={"service": "embedding_service"},
        )
        self.original_error = original_error


class SearchError(MCPError):
    """Ошибка поиска"""

    def __init__(self, message: str):
        super().__init__(
            message=f"Ошибка поиска: {message}",
            code=500,
        )


class QdrantError(MCPError):
    """Ошибка работы с Qdrant"""

    def __init__(self, message: str):
        super().__init__(
            message=f"Ошибка Qdrant: {message}",
            code=500,
            details={"service": "qdrant"},
        )


class ValidationError(MCPError):
    """Ошибка валидации входных данных"""

    def __init__(self, message: str, field: Optional[str] = None):
        super().__init__(
            message=message,
            code=400,
            details={"field": field} if field else {},
        )
