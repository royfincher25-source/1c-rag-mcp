"""
Тесты для Embedding Service

Запуск:
    pytest tests/test_embedding_service.py -v
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Добавляем корень проекта в путь
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestTextSplitting:
    """Тесты для разбиения длинных текстов"""

    def test_split_long_text_shorter_than_max(self):
        """Тест: короткий текст не разбивается"""
        from embeddings.embedding_service import split_long_text

        text = "Короткий текст"
        chunks = split_long_text(text, max_length=512)

        assert len(chunks) == 1
        assert chunks[0] == text

    def test_split_long_text_basic(self):
        """Тест: длинный текст разбивается на части"""
        from embeddings.embedding_service import split_long_text

        text = "А" * 1000
        chunks = split_long_text(text, max_length=512)

        assert len(chunks) > 1
        # Все чанки кроме последнего должны быть <= max_length
        for chunk in chunks[:-1]:
            assert len(chunk) <= 512

    def test_split_at_newline(self):
        """Тест: разбиение по newline"""
        from embeddings.embedding_service import split_long_text

        text = "A" * 200 + "\n" + "B" * 200 + "\n" + "C" * 200
        chunks = split_long_text(text, max_length=300)

        assert len(chunks) > 1
        # Проверяем что тексты не пустые
        for chunk in chunks:
            assert len(chunk) > 0

    def test_split_overlap_preserves_context(self):
        """Тест: перекрытие сохраняет контекст"""
        from embeddings.embedding_service import split_long_text, TEXT_OVERLAP_RATIO

        assert TEXT_OVERLAP_RATIO == 0.1
        text = "X" * 1000
        chunks = split_long_text(text, max_length=512)

        # Перекрытие должно быть
        total_len = sum(len(c) for c in chunks)
        assert total_len > 1000  # Перекрытие увеличивает суммарную длину


class TestMergeSplitEmbeddings:
    """Тесты для объединения эмбеддингов разбитых текстов"""

    def test_merge_no_splits(self):
        """Тест: тексты не разбивались — возвращаем как есть"""
        import torch
        from embeddings.embedding_service import merge_split_embeddings

        embeddings = [[0.1] * 384, [0.2] * 384]
        original_texts = ["short", "also short"]

        result = merge_split_embeddings(embeddings, original_texts, max_length=512)

        assert len(result) == 2
        assert isinstance(result, torch.Tensor)

    def test_merge_with_splits(self):
        """Тест: разбитые тексты объединяются усреднением"""
        import torch
        import numpy as np
        from embeddings.embedding_service import merge_split_embeddings

        # Эмбеддинги для разбитого текста
        embeddings = [
            [0.1] * 384,  # часть 1
            [0.3] * 384,  # часть 2
            [0.5] * 384,  # отдельный короткийкий
        ]
        # Первый текст длинный (> 512), второй короткий
        original_texts = ["A" * 1000, "short"]

        result = merge_split_embeddings(embeddings, original_texts, max_length=512)

        # Должно быть 2 эмбеддинга (усреднённый + оригинальный)
        assert len(result) == 2
        # Усреднение первых двух
        expected_avg = np.mean([[0.1] * 384, [0.3] * 384], axis=0)
        np.testing.assert_array_almost_equal(result[0].numpy(), expected_avg, decimal=5)


class TestEmbeddingRequest:
    """Тесты для валидации запросов"""

    def test_valid_request(self):
        """Тест: валидный запрос"""
        from embeddings.embedding_service import EmbeddingRequest

        request = EmbeddingRequest(
            texts=["Тест"],
            task="retrieval.passage",
            batch_size=32,
        )

        assert request.texts == ["Тест"]
        assert request.task == "retrieval.passage"
        assert request.batch_size == 32

    def test_batch_size_validation(self):
        """Тест: валидация размера батча"""
        from embeddings.embedding_service import EmbeddingRequest

        # Слишком маленький batch_size
        with pytest.raises(Exception):
            EmbeddingRequest(texts=["test"], batch_size=0)

        # Слишком большой batch_size
        with pytest.raises(Exception):
            EmbeddingRequest(texts=["test"], batch_size=300)

    def test_empty_texts_rejected(self):
        """Тест: пустой список текстов"""
        from embeddings.embedding_service import EmbeddingRequest

        # EmbeddingRequest допускает пустой список, но API должен отклонить
        request = EmbeddingRequest(texts=[])
        assert request.texts == []


class TestEmbeddingAPI:
    """Тесты для API endpoints"""

    @pytest.fixture
    def client(self):
        """Тестовый клиент FastAPI"""
        from fastapi.testclient import TestClient
        from embeddings.embedding_service import app

        return TestClient(app)

    @patch('embeddings.embedding_service.model')
    def test_generate_embeddings_single_text(self, mock_model, client):
        """Тест: генерация эмбеддинга для одного текста"""
        import numpy as np
        mock_model.encode.return_value = np.array([[0.1] * 384])
        mock_model.encode.__name__ = "encode"

        response = client.post(
            "/embed",
            json={"texts": ["Тест"], "task": "retrieval.passage"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "embeddings" in data
        assert len(data["embeddings"]) == 1

    def test_generate_embeddings_empty_texts(self, client):
        """Тест: пустой список текстов — ошибка 400"""
        response = client.post(
            "/embed",
            json={"texts": []}
        )

        assert response.status_code == 400

    def test_health_endpoint(self, client):
        """Тест: health check endpoint"""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "embedding_service"

    def test_model_info_endpoint(self, client):
        """Тест: model info endpoint"""
        response = client.get("/model-info")

        assert response.status_code == 200
        data = response.json()
        assert "model_name" in data
        assert "dimensions" in data
        assert "available_models" in data


class TestEmbeddingServiceError:
    """Тесты для исключений"""

    def test_embedding_service_error(self):
        """Тест: EmbeddingServiceError"""
        from common.exceptions import EmbeddingServiceError

        error = EmbeddingServiceError("Тестовая ошибка")
        assert str(error) == "Тестовая ошибка"
        assert isinstance(error, Exception)


class TestConfigLoading:
    """Тесты для загрузки конфигурации"""

    @patch('embeddings.embedding_service.json.load')
    @patch('embeddings.embedding_service.open')
    def test_load_config_success(self, mock_open, mock_json_load):
        """Тест: успешная загрузка config"""
        mock_json_load.return_value = {
            "model": {
                "name": "test-model",
                "trust_remote_code": False,
                "default_task": "retrieval.passage"
            },
            "models_info": {
                "test-model": {
                    "dimensions": 384,
                    "supports_task": False
                }
            }
        }

        from embeddings.embedding_service import load_config

        config = load_config()
        assert config["model"]["name"] == "test-model"

    @patch('embeddings.embedding_service.open', side_effect=FileNotFoundError)
    def test_load_config_notfound(self, mock_open):
        """Тест: config не найден — используется дефолт"""
        from embeddings.embedding_service import load_config

        config = load_config()
        assert "model" in config
        assert "models_info" in config
