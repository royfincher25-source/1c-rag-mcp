"""
Модульные тесты для MCP сервера 1C RAG

Запуск:
    pytest tests/test_mcp_server.py -v

Или:
    python -m pytest tests/test_mcp_server.py -v
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from mcp.mcp_server import format_search_results, rag_search


class TestFormatSearchResults:
    """Тесты для функции форматирования результатов поиска"""

    def test_empty_results(self):
        """Тест: пустые результаты"""
        results = []
        output = format_search_results(
            results=results,
            query="Справочник",
            collection_name="1c_rag",
            search_type="мультивекторный (RRF)",
            filter_text=""
        )

        assert "ничего не найдено" in output
        assert "Справочник" in output
        assert "1c_rag" in output

    def test_single_result(self):
        """Тест: один результат"""
        results = [{
            "score": 0.95,
            "object_name": "Справочник.Номенклатура",
            "object_type": "Справочник",
            "description": "Описание справочника"
        }]

        output = format_search_results(
            results=results,
            query="Справочник",
            collection_name="1c_rag",
            search_type="мультивекторный (RRF)"
        )

        assert "Результаты поиска" in output
        assert "Результат 1" in output
        assert "0.950" in output
        assert "Справочник.Номенклатура" in output
        assert "Справочник" in output
        assert "Описание справочника" in output

    def test_multiple_results(self):
        """Тест: несколько результатов"""
        results = [
            {
                "score": 0.95,
                "object_name": "Справочник.Номенклатура",
                "object_type": "Справочник",
                "description": "Описание 1"
            },
            {
                "score": 0.87,
                "object_name": "Документ.Реализация",
                "object_type": "Документ",
                "description": "Описание 2"
            }
        ]

        output = format_search_results(
            results=results,
            query="Торговля",
            collection_name="1c_rag"
        )

        assert "Результат 1" in output
        assert "Результат 2" in output
        assert "0.950" in output
        assert "0.870" in output

    def test_missing_fields(self):
        """Тест: отсутствие полей в результате"""
        results = [{
            "score": 0.9
            # object_name, object_type, description отсутствуют
        }]

        output = format_search_results(
            results=results,
            query="Тест",
            collection_name="test_collection"
        )

        assert "Н/Д" in output  # Должно показать "Н/Д" для отсутствующих полей

    def test_default_parameters(self):
        """Тест: параметры по умолчанию"""
        results = [{
            "score": 0.9,
            "object_name": "Test",
            "object_type": "Test",
            "description": "Test"
        }]

        # Вызов без указания search_type и filter_text
        output = format_search_results(
            results=results,
            query="Test",
            collection_name="test"
        )

        assert "мультивекторный (RRF)" in output


class TestRagSearch:
    """Тесты для функции RAG поиска"""

    @patch('mcp.mcp_server.qdrant_client')
    @patch('mcp.mcp_server.get_query_embedding')
    def test_multivector_search(self, mock_get_embedding, mock_qdrant):
        """Тест: мультивекторный поиск"""
        # Моки
        mock_get_embedding.return_value = [0.1] * 1024
        mock_qdrant.query_points.return_value = Mock(points=[])

        # Вызов
        results = rag_search(
            query="Тест",
            collection_name="test_collection",
            limit=5,
            use_multivector=True
        )

        # Проверки
        assert results == []
        mock_get_embedding.assert_called_once_with("Тест")
        mock_qdrant.query_points.assert_called_once()

        # Проверка что использовался мультивекторный поиск
        call_args = mock_qdrant.query_points.call_args
        assert 'prefetch' in call_args.kwargs
        assert len(call_args.kwargs['prefetch']) == 2  # Два вектора

    @patch('mcp.mcp_server.qdrant_client')
    @patch('mcp.mcp_server.get_query_embedding')
    def test_single_vector_search(self, mock_get_embedding, mock_qdrant):
        """Тест: обычный поиск по одному вектору"""
        mock_get_embedding.return_value = [0.1] * 1024
        mock_qdrant.query_points.return_value = Mock(points=[])

        results = rag_search(
            query="Тест",
            collection_name="test_collection",
            use_multivector=False
        )

        assert results == []

        # Проверка что использовался обычный поиск
        call_args = mock_qdrant.query_points.call_args
        assert 'prefetch' not in call_args.kwargs
        assert 'query' in call_args.kwargs

    @patch('mcp.mcp_server.qdrant_client')
    @patch('mcp.mcp_server.get_query_embedding')
    def test_with_object_type_filter(self, mock_get_embedding, mock_qdrant):
        """Тест: поиск с фильтром по типу объекта"""
        mock_get_embedding.return_value = [0.1] * 1024
        mock_qdrant.query_points.return_value = Mock(points=[])

        results = rag_search(
            query="Справочник",
            collection_name="test_collection",
            object_type="Справочник"
        )

        # Проверка что фильтр был передан
        call_args = mock_qdrant.query_points.call_args
        assert 'query_filter' in call_args.kwargs
        assert call_args.kwargs['query_filter'] is not None


class TestSearch1CDocumentation:
    """Тесты для MCP инструмента search_1c_documentation"""

    @patch('mcp.mcp_server.qdrant_client')
    @patch('mcp.mcp_server.rag_search')
    @patch('mcp.mcp_server.get_http_headers')
    def test_search_success(self, mock_headers, mock_rag_search, mock_qdrant):
        """Тест: успешный поиск"""
        # Моки
        mock_headers.return_value = {}
        mock_qdrant.collection_exists.return_value = True
        mock_rag_search.return_value = [{
            "score": 0.95,
            "object_name": "Справочник.Номенклатура",
            "object_type": "Справочник",
            "description": "Описание"
        }]

        # Импортируем после моков
        from mcp.mcp_server import search_1c_documentation

        result = search_1c_documentation("Справочник")

        assert "Результаты поиска" in result
        assert "Справочник.Номенклатура" in result
        mock_rag_search.assert_called_once()

    @patch('mcp.mcp_server.qdrant_client')
    @patch('mcp.mcp_server.get_http_headers')
    def test_collection_not_exists(self, mock_headers, mock_qdrant):
        """Тест: коллекция не существует"""
        mock_headers.return_value = {}
        mock_qdrant.collection_exists.return_value = False

        from mcp.mcp_server import search_1c_documentation

        result = search_1c_documentation("Тест")

        assert "Ошибка: коллекция" in result
        assert "не существует" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
