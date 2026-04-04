"""Routes для MCP сервера"""

from routes.handlers import (
    health_check,
    manual_search,
    root,
    simple_jsonrpc,
)

__all__ = [
    "root",
    "health_check",
    "simple_jsonrpc",
    "manual_search",
]
