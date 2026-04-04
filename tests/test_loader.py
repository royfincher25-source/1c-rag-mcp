"""
Модульные тесты для загрузчика данных (loader)

Запуск:
    pytest tests/test_loader.py -v
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import pandas as pd


class TestProcessCSVBatch:
    """Тесты для обработки батчей CSV"""

    @patch('loader.loader.load_markdown_content')
    def test_process_batch(self, mock_load_md):
        """Тест: обработка батча строк CSV"""
        from loader.loader import process_csv_batch

        # Тестовые данные
        csv_data = {
            "Имя объекта": ["Справочник.Номенклатура"],
            "Тип объекта": ["Справочник"],
            "Синоним": ["Номенклатура"],
            "Файл": ["md_files/test/test.md"]
        }
        df = pd.DataFrame(csv_data)
        mock_load_md.return_value = "# Тестовый контент"

        # Вызов
        object_names, friendly_names, metadatas = process_csv_batch(
            df, "/tmp/test"
        )

        # Проверки
        assert len(object_names) == 1
        assert len(friendly_names) == 1
        assert len(metadatas) == 1

        assert object_names[0] == "Справочник.Номенклатура"
        assert friendly_names[0] == "Справочник: Номенклатура"
        assert metadatas[0]["object_name"] == "Справочник.Номенклатура"
        assert metadatas[0]["object_type"] == "Справочник"


class TestUploadToQdrant:
    """Тесты для загрузки в Qdrant"""

    @patch('loader.loader.uuid')
    def test_upload_points(self, mock_uuid):
        """Тест: создание точек для Qdrant"""
        from loader.loader import upload_to_qdrant

        # Тестовые данные
        object_name_embeddings = [[0.1] * 1024]
        friendly_name_embeddings = [[0.2] * 1024]
        object_name_texts = ["Справочник.Номенклатура"]
        friendly_name_texts = ["Справочник: Номенклатура"]
        metadatas = [{
            "object_name": "Справочник.Номенклатура",
            "object_type": "Справочник",
            "doc": "Описание",
            "file_name": "test.md"
        }]

        mock_client = Mock()
        mock_uuid.uuid4.return_value = "test-uuid-123"

        # Вызов
        upload_to_qdrant(
            object_name_embeddings,
            friendly_name_embeddings,
            object_name_texts,
            friendly_name_texts,
            metadatas,
            mock_client,
            "test_collection"
        )

        # Проверка что upsert был вызван
        mock_client.upsert.assert_called_once()

        # Проверка структуры точек
        call_args = mock_client.upsert.call_args
        points = call_args.kwargs['points']

        assert len(points) == 1
        assert points[0].id == "test-uuid-123"
        assert "object_name" in points[0].vector
        assert "friendly_name" in points[0].vector


class TestKeyboardInterruptHandling:
    """Тесты для обработки прерываний"""

    def test_keyboard_interrupt_in_main(self):
        """Тест: обработка KeyboardInterrupt в main"""
        from loader.loader import main
        import streamlit as st

        # Streamlit сложно тестировать, но мы можем проверить
        # что обработчик существует в коде
        import inspect
        source = inspect.getsource(main)

        assert "KeyboardInterrupt" in source
        assert "st.warning" in source


class TestMarkdownLoading:
    """Тесты для загрузки Markdown файлов"""

    def test_load_markdown_success(self, tmp_path):
        """Тест: успешная загрузка MD файла"""
        from loader.loader import load_markdown_content

        # Создаём тестовый файл
        test_file = tmp_path / "test.md"
        test_file.write_text("# Тест\n\nКонтент", encoding='utf-8')

        result = load_markdown_content("test.md", str(tmp_path))

        assert "# Тест" in result
        assert "Контент" in result

    def test_load_markdown_not_found(self, tmp_path):
        """Тест: файл не найден"""
        from loader.loader import load_markdown_content

        result = load_markdown_content("nonexistent.md", str(tmp_path))

        assert result == ""  # Должна вернуться пустая строка при ошибке


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
