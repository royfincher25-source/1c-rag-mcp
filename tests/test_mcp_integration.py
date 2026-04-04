"""
Интеграционные тесты для MCP сервера

Тесты с реальным подключением к Docker-контейнерам.
Запуск:
    pytest tests/test_mcp_integration.py -v -m integration

Или (если сервер уже запущен):
    pytest tests/test_mcp_integration.py -v
"""

import pytest
import requests
import time
from typing import Any, Dict, Optional

MCP_SERVER_URL = "http://localhost:8001"
EMBEDDING_SERVICE_URL = "http://localhost:5000"
QDRANT_URL = "http://localhost:6333"
REQUEST_TIMEOUT = 10


def _skip_if_not_running(url: str, service_name: str) -> None:
    """Пропустить тест если сервис не запущен"""
    try:
        response = requests.get(url, timeout=3)
        # 200 или 404 — сервис запущен
        if response.status_code not in (200, 404, 405):
            pytest.skip(f"{service_name} вернул статус {response.status_code}")
    except requests.ConnectionError:
        pytest.skip(f"{service_name} не запущен на {url}")


class TestQdrantConnection:
    """Тесты подключения к Qdrant"""

    @pytest.mark.integration
    def test_qdrant_health(self):
        """Тест: Qdrant health check"""
        _skip_if_not_running(f"{QDRANT_URL}/healthz", "Qdrant")

        response = requests.get(f"{QDRANT_URL}/healthz", timeout=5)
        assert response.status_code == 200

    @pytest.mark.integration
    def test_qdrant_collections_list(self):
        """Тест: получение списка коллекций Qdrant"""
        _skip_if_not_running(f"{QDRANT_URL}/healthz", "Qdrant")

        response = requests.get(f"{QDRANT_URL}/collections", timeout=5)
        assert response.status_code == 200
        data = response.json()
        assert "collections" in data or "status" in data


class TestEmbeddingServiceConnection:
    """Тесты подключения к Embedding Service"""

    @pytest.mark.integration
    def test_embedding_health(self):
        """Тест: Embedding Service health check"""
        _skip_if_not_running(f"{EMBEDDING_SERVICE_URL}/health", "Embedding Service")

        response = requests.get(f"{EMBEDDING_SERVICE_URL}/health", timeout=5)
        assert response.status_code == 200
        data = response.json()
        assert data.get("status") == "healthy"

    @pytest.mark.integration
    def test_embedding_model_info(self):
        """Тест: модель информация"""
        _skip_if_not_running(f"{EMBEDDING_SERVICE_URL}/model-info", "Embedding Service")

        response = requests.get(f"{EMBEDDING_SERVICE_URL}/model-info", timeout=5)
        assert response.status_code == 200
        data = response.json()
        assert "model_name" in data
        assert "dimensions" in data

    @pytest.mark.integration
    def test_embedding_generation(self):
        """Тест: реальная генерация эмбеддинга"""
        _skip_if_not_running(f"{EMBEDDING_SERVICE_URL}/health", "Embedding Service")

        response = requests.post(
            f"{EMBEDDING_SERVICE_URL}/embed",
            json={"texts": ["Тест"], "task": "retrieval.query"},
            timeout=30,
        )
        assert response.status_code == 200
        data = response.json()
        assert "embeddings" in data
        assert len(data["embeddings"]) == 1
        assert isinstance(data["embeddings"][0], list)
        assert len(data["embeddings"][0]) > 0  # Проверка размерности


class TestMCPServerIntegration:
    """Интеграционные тесты MCP сервера"""

    @pytest.mark.integration
    def test_mcp_health_endpoint(self):
        """Тест: health endpoint MCP сервера"""
        _skip_if_not_running(f"{MCP_SERVER_URL}/health", "MCP Server")

        response = requests.get(f"{MCP_SERVER_URL}/health", timeout=5)
        assert response.status_code == 200
        data = response.json()
        assert "status" in data

    @pytest.mark.integration
    def test_mcp_root_endpoint(self):
        """Тест: root endpoint MCP сервера"""
        _skip_if_not_running(f"{MCP_SERVER_URL}/", "MCP Server")

        response = requests.get(f"{MCP_SERVER_URL}/", timeout=5)
        assert response.status_code == 200
        data = response.json()
        assert "message" in data

    @pytest.mark.integration
    def test_mcp_jsonrpc_initialize(self):
        """Тест: JSON-RPC initialize"""
        _skip_if_not_running(f"{MCP_SERVER_URL}/jsonrpc", "MCP Server")

        response = requests.post(
            f"{MCP_SERVER_URL}/jsonrpc",
            json={
                "jsonrpc": "2.0",
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "test-client", "version": "1.0"},
                },
                "id": 1,
            },
            timeout=REQUEST_TIMEOUT,
        )

        # MCP сервер может вернуть 200 с SSE ответом
        assert response.status_code == 200
        # Проверяем что это SSE формат
        assert "data:" in response.text or "event:" in response.text

    @pytest.mark.integration
    def test_mcp_jsonrpc_tools_list(self):
        """Тест: JSON-RPC tools/list"""
        _skip_if_not_running(f"{MCP_SERVER_URL}/jsonrpc", "MCP Server")

        response = requests.post(
            f"{MCP_SERVER_URL}/jsonrpc",
            json={
                "jsonrpc": "2.0",
                "method": "tools/list",
                "params": {},
                "id": 1,
            },
            timeout=REQUEST_TIMEOUT,
        )

        assert response.status_code == 200
        assert "data:" in response.text
        # Извлекаем JSON из SSE
        for line in response.text.split("\n"):
            if line.startswith("data:"):
                import json

                data = json.loads(line[5:].strip())
                if "result" in data:
                    tools = data["result"].get("tools", [])
                    # Должно быть минимум 5 инструментов
                    assert len(tools) >= 5
                    break

    @pytest.mark.integration
    def test_mcp_rest_search_validation(self):
        """Тест: REST search endpoint — валидация"""
        _skip_if_not_running(f"{MCP_SERVER_URL}/search", "MCP Server")

        # Пустой запрос должен вернуть 400
        response = requests.post(
            f"{MCP_SERVER_URL}/search",
            json={"query": ""},
            timeout=REQUEST_TIMEOUT,
        )
        assert response.status_code == 400

    @pytest.mark.integration
    def test_mcp_session_management(self):
        """Тест: session management через /mcp endpoint"""
        _skip_if_not_running(f"{MCP_SERVER_URL}/mcp", "MCP Server")

        # Первый запрос без session-id (должен сгенерироваться)
        response = requests.post(
            f"{MCP_SERVER_URL}/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1.0"},
                },
                "id": 1,
            },
            timeout=REQUEST_TIMEOUT,
        )

        assert response.status_code in (200, 201, 400, 405)


class TestQdrantServiceLifecycle:
    """Тесты для QdrantService lifecycle"""

    def test_qdrant_service_connect_on_demand(self):
        """Тест: подключение при первом обращении"""
        from unittest.mock import patch, MagicMock
        from mcp.services.qdrant import QdrantService

        service = QdrantService(host="localhost", port=6333)
        assert service._client is None

        # Мокируем QdrantClient
        with patch('mcp.services.qdrant.QdrantClient') as MockClient:
            mock_instance = MagicMock()
            mock_instance.get_collections.return_value = MagicMock(collections=[])
            MockClient.return_value = mock_instance

            # Первое обращение — должно создать клиент
            client = service.client
            MockClient.assert_called_once()
            assert client is not None

    def test_qdrant_service_health_check(self):
        """Тест: health check QdrantService"""
        from unittest.mock import MagicMock, patch
        from mcp.services.qdrant import QdrantService

        service = QdrantService()

        # Без клиента — не здоров
        assert not service._is_healthy()

        # С клиентом который отвечает
        with patch.object(service, '_client', create=True) as mock_client:
            mock_client.get_collections.return_value = MagicMock(collections=[])
            assert service._is_healthy()

        # С клиентом который падает
        with patch.object(service, '_client', create=True) as mock_client:
            mock_client.get_collections.side_effect = Exception("connection refused")
            assert not service._is_healthy()

    def test_qdrant_service_shutdown(self):
        """Тест: shutdown закрывает клиент"""
        from unittest.mock import MagicMock
        from mcp.services.qdrant import QdrantService

        service = QdrantService()
        service._client = MagicMock()

        service.shutdown()
        assert service._client is None
