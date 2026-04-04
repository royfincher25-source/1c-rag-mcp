"""Middleware для MCP сервера"""

import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class SessionIdMiddleware(BaseHTTPMiddleware):
    """Middleware для автоматического добавления mcp-session-id если его нет.

    Это позволяет MCP клиентам, которые не поддерживают session management,
    работать с streamable-http транспортом FastMCP.
    """

    async def dispatch(self, request: Request, call_next):
        # Добавляем session-id только для /mcp endpoint если его нет
        if request.url.path == "/mcp" and "mcp-session-id" not in request.headers:
            # Генерируем уникальный session-id
            session_id = str(uuid.uuid4())
            # Безопасно добавляем заголовок через официальный Starlette API
            request.scope["headers"] = request.scope.get("headers", []) + [
                (b"mcp-session-id", session_id.encode())
            ]
        response = await call_next(request)
        return response
