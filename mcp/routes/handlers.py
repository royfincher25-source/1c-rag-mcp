"""REST routes для MCP сервера"""

import json
import logging
from typing import Dict

from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from config import (
    COLLECTION_NAME,
    EMBEDDING_SERVICE_URL,
    HEALTH_CHECK_TIMEOUT,
    SERVER_NAME,
)
from services.qdrant import qdrant_service

logger = logging.getLogger(__name__)


async def root(request: Request) -> JSONResponse:
    """Корневой endpoint"""
    return JSONResponse({"message": "1C RAG MCP запущен"})


async def health_check(request: Request) -> JSONResponse:
    """Проверка работоспособности сервера и подключений"""
    try:
        qdrant_status = "OK"
        try:
            qdrant_service.client.get_collections()
        except Exception:
            qdrant_status = "UNAVAILABLE"

        embedding_status = "OK"
        try:
            import requests

            response = requests.get(
                f"{EMBEDDING_SERVICE_URL}/health", timeout=HEALTH_CHECK_TIMEOUT
            )
            if response.status_code != 200:
                embedding_status = "UNAVAILABLE"
        except requests.RequestException:
            embedding_status = "UNAVAILABLE"

        return JSONResponse(
            {
                "status": "healthy",
                "qdrant": qdrant_status,
                "embedding_service": embedding_status,
                "collection": COLLECTION_NAME,
            }
        )
    except Exception as e:
        return JSONResponse({"status": "unhealthy", "error": str(e)})


def create_sse_response(data: Dict) -> Response:
    """Создаёт SSE ответ из данных JSON-RPC"""
    sse_data = json.dumps(data, ensure_ascii=False)
    return Response(
        content=f"event: message\ndata: {sse_data}\n\n",
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def simple_jsonrpc(request: Request) -> Response:
    """Простой HTTP JSON-RPC endpoint для MCP SuperAssistant и других клиентов."""
    if request.method == "GET":
        return Response(
            content="event: endpoint\ndata: /jsonrpc\n\n",
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
        )

    try:
        req_data = await request.json()

        if not isinstance(req_data, dict):
            return create_sse_response(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": "Invalid Request"},
                }
            )

        method = req_data.get("method")
        req_id = req_data.get("id")

        from server import mcp

        if method == "tools/list":
            tools = []
            tools_dict = await mcp.get_tools()
            for tool_name, tool in tools_dict.items():
                tools.append(
                    {
                        "name": tool.name,
                        "description": tool.description or "",
                        "inputSchema": (
                            tool.inputSchema
                            if hasattr(tool, "inputSchema")
                            else {"type": "object", "properties": {}}
                        ),
                    }
                )

            return create_sse_response(
                {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}
            )

        elif method == "initialize":
            return create_sse_response(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "serverInfo": {"name": SERVER_NAME, "version": "1.0.0"},
                        "capabilities": {"tools": {}},
                    },
                }
            )

        elif method == "tools/call":
            params = req_data.get("params", {})
            name = params.get("name")
            arguments = params.get("arguments", {})

            try:
                tools_dict = await mcp.get_tools()
                if name in tools_dict:
                    tool = tools_dict[name]
                    if hasattr(tool, "fn") and callable(tool.fn):
                        result = tool.fn(**arguments)
                        return create_sse_response(
                            {
                                "jsonrpc": "2.0",
                                "id": req_id,
                                "result": {
                                    "content": [{"type": "text", "text": str(result)}]
                                },
                            }
                        )
                    else:
                        return create_sse_response(
                            {
                                "jsonrpc": "2.0",
                                "id": req_id,
                                "error": {
                                    "code": -32603,
                                    "message": f"Tool {name} is not callable",
                                },
                            }
                        )
                else:
                    return create_sse_response(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "error": {
                                "code": -32601,
                                "message": f"Tool not found: {name}",
                            },
                        }
                    )
            except Exception as e:
                return create_sse_response(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {
                            "code": -32603,
                            "message": f"Tool execution error: {str(e)}",
                        },
                    }
                )

        elif method == "ping":
            return create_sse_response(
                {"jsonrpc": "2.0", "id": req_id, "result": {"status": "ok"}}
            )

        elif method and method.startswith("notifications/"):
            if req_id is not None:
                return create_sse_response(
                    {"jsonrpc": "2.0", "id": req_id, "result": {}}
                )
            else:
                return Response(content=": \n\n", media_type="text/event-stream")

        elif method == "resources/list":
            return create_sse_response(
                {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}
            )

        elif method == "prompts/list":
            return create_sse_response(
                {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}
            )

        else:
            return create_sse_response(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }
            )

    except json.JSONDecodeError:
        return create_sse_response(
            {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        )
    except Exception as e:
        return create_sse_response(
            {
                "jsonrpc": "2.0",
                "id": req_data.get("id") if "req_data" in locals() else None,
                "error": {"code": -32603, "message": f"Internal error: {str(e)}"},
            }
        )


async def manual_search(request: Request) -> JSONResponse:
    """REST endpoint для ручного тестирования поиска"""
    try:
        req_data = await request.json()
        logger.debug(f"Search request: {req_data}")

        from models.search import SearchRequest

        search_request = SearchRequest(**req_data)

        collection_name = request.headers.get("x-collection-name") or COLLECTION_NAME

        if not qdrant_service.client.collection_exists(collection_name):
            return JSONResponse(
                {"error": f"Коллекция '{collection_name}' не существует в Qdrant."},
                status_code=400,
            )

        from tools.search import rag_search as do_rag_search

        results = do_rag_search(
            query=search_request.query,
            collection_name=collection_name,
            object_type=search_request.object_type,
            limit=search_request.limit,
            use_multivector=search_request.use_multivector,
        )

        return JSONResponse(
            {
                "query": search_request.query,
                "object_type": search_request.object_type,
                "collection_name": collection_name,
                "limit": search_request.limit,
                "use_multivector": search_request.use_multivector,
                "results_count": len(results),
                "results": results,
            }
        )

    except ValueError as e:
        return JSONResponse(
            {"error": f"Ошибка валидации данных: {str(e)}"}, status_code=400
        )
    except Exception as e:
        return JSONResponse({"error": f"Ошибка поиска: {str(e)}"}, status_code=500)
