"""
Тесты для модуля дедупликации loader

Запуск:
    pytest tests/test_loader_dedup.py -v
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import pandas as pd
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestAnalyzeDuplicates:
    """Тесты анализа дублей"""

    @patch('loader.dedup.QdrantClient')
    def test_no_collection_exists(self, mock_client_cls):
        """Тест: коллекция не существует — все данные новые"""
        from loader.dedup import analyze_duplicates

        mock_client = Mock()
        mock_client.collection_exists.return_value = False

        df = pd.DataFrame({
            "Имя объекта": ["Справочник.Номенклатура"],
            "Тип объекта": ["Справочник"],
            "Синоним": ["Номенклатура"],
            "Файл": ["md_files/test.md"],
        })

        report = analyze_duplicates(mock_client, "test_collection", df)

        assert not report.has_duplicates
        assert report.upload_count == 1
        assert report.skip_count == 0

    @patch('loader.dedup.get_existing_files_in_collection')
    def test_no_duplicate_files(self, mock_get_files):
        """Тест: нет пересекающихся файлов — всё новое"""
        from loader.dedup import analyze_duplicates

        mock_client = Mock()
        mock_client.collection_exists.return_value = True
        mock_get_files.return_value = {"other_file.md"}

        df = pd.DataFrame({
            "Имя объекта": ["Справочник.Номенклатура"],
            "Тип объекта": ["Справочник"],
            "Синоним": ["Номенклатура"],
            "Файл": ["md_files/new_file.md"],
        })

        report = analyze_duplicates(mock_client, "test_collection", df)

        assert not report.has_duplicates
        assert report.upload_count == 1
        assert report.skip_count == 0

    @patch('loader.dedup.get_existing_files_in_collection')
    @patch('loader.dedup.get_existing_object_names_for_files')
    def test_duplicate_files_with_same_objects(self, mock_get_names, mock_get_files):
        """Тест: файлы пересекаются, object_name совпадают — все дубли"""
        from loader.dedup import analyze_duplicates

        mock_client = Mock()
        mock_client.collection_exists.return_value = True
        mock_get_files.return_value = {"md_files/test.md"}
        mock_get_names.return_value = {"Справочник.Номенклатура"}

        df = pd.DataFrame({
            "Имя объекта": ["Справочник.Номенклатура"],
            "Тип объекта": ["Справочник"],
            "Синоним": ["Номенклатура"],
            "Файл": ["md_files/test.md"],
        })

        report = analyze_duplicates(mock_client, "test_collection", df)

        assert report.has_duplicates
        assert report.skip_count == 1
        assert report.upload_count == 0

    @patch('loader.dedup.get_existing_files_in_collection')
    @patch('loader.dedup.get_existing_object_names_for_files')
    def test_duplicate_files_with_new_objects(self, mock_get_names, mock_get_files):
        """Тест: файлы пересекаются, но object_name новые — всё на загрузку"""
        from loader.dedup import analyze_duplicates

        mock_client = Mock()
        mock_client.collection_exists.return_value = True
        mock_get_files.return_value = {"md_files/test.md"}
        mock_get_names.return_value = {"Старый.Объект"}  # Другой объект

        df = pd.DataFrame({
            "Имя объекта": ["Новый.Объект"],
            "Тип объекта": ["Справочник"],
            "Синоним": ["Новый"],
            "Файл": ["md_files/test.md"],
        })

        report = analyze_duplicates(mock_client, "test_collection", df)

        assert not report.has_duplicates  # Нет именно дублей по object_name
        assert report.upload_count == 1

    @patch('loader.dedup.get_existing_files_in_collection')
    @patch('loader.dedup.get_existing_object_names_for_files')
    def test_mixed_duplicates(self, mock_get_names, mock_get_files):
        """Тест: часть дубли, часть новые"""
        from loader.dedup import analyze_duplicates

        mock_client = Mock()
        mock_client.collection_exists.return_value = True
        mock_get_files.return_value = {"md_files/test.md"}
        mock_get_names.return_value = {"Справочник.Номенклатура"}  # Уже есть

        df = pd.DataFrame({
            "Имя объекта": [
                "Справочник.Номенклатура",   # Дубль
                "Справочник.Контрагенты",    # Новый
                "Документ.Реализация",       # Новый
            ],
            "Тип объекта": ["Справочник", "Справочник", "Документ"],
            "Синоним": ["Номенклатура", "Контрагенты", "Реализация"],
            "Файл": ["md_files/test.md"] * 3,
        })

        report = analyze_duplicates(mock_client, "test_collection", df)

        assert report.has_duplicates
        assert report.skip_count == 1
        assert report.upload_count == 2


class TestGetExistingFiles:
    """Тесты получения существующих файлов"""

    def test_get_existing_files_empty_collection(self):
        """Тест: пустая коллекция — нет файлов"""
        from loader.dedup import get_existing_files_in_collection

        mock_client = Mock()
        mock_client.scroll.return_value = ([], None)

        files = get_existing_files_in_collection(mock_client, "test")

        assert files == set()

    def test_get_existing_files_with_data(self):
        """Тест: коллекция с данными"""
        from loader.dedup import get_existing_files_in_collection

        mock_client = Mock()
        mock_client.scroll.return_value = (
            [
                Mock(payload={"file_name": "a.md"}),
                Mock(payload={"file_name": "b.md"}),
                Mock(payload={"file_name": "a.md"}),  # Дубль
            ],
            None,
        )

        files = get_existing_files_in_collection(mock_client, "test")

        assert files == {"a.md", "b.md"}


class TestFormatDedupReport:
    """Тесты форматирования отчёта"""

    def test_format_no_duplicates(self):
        """Тест: нет дублей"""
        from loader.dedup import format_dedup_report

        report = Mock()
        report.total_csv_rows = 100
        report.unique_files_in_csv = {"a.md", "b.md"}
        report.duplicate_files = set()
        report.new_files = {"a.md", "b.md"}
        report.skip_count = 0
        report.upload_count = 100
        report.has_duplicates = False

        output = format_dedup_report(report)

        assert "Дублей не найдено" in output
        assert "100" in output

    def test_format_with_duplicates(self):
        """Тест: есть дубли"""
        from loader.dedup import format_dedup_report

        report = Mock()
        report.total_csv_rows = 50
        report.unique_files_in_csv = {"a.md", "b.md"}
        report.duplicate_files = {"a.md"}
        report.new_files = {"b.md"}
        report.skip_count = 20
        report.upload_count = 30
        report.has_duplicates = True

        output = format_dedup_report(report)

        assert "Файлы с дублями" in output
        assert "a.md" in output
        assert "20" in output
        assert "30" in output


class TestDeleteExistingObjects:
    """Тесты удаления существующих объектов"""

    def test_delete_empty_list(self):
        """Тест: пустой список — ничего не удаляется"""
        from loader.loader import delete_existing_objects

        mock_client = Mock()
        count = delete_existing_objects(mock_client, "test", [])

        assert count == 0
        mock_client.delete.assert_not_called()

    def test_delete_single_object(self):
        """Тест: удаление одного объекта"""
        from loader.loader import delete_existing_objects

        mock_client = Mock()
        count = delete_existing_objects(mock_client, "test", ["Object1"])

        assert count == 1
        mock_client.delete.assert_called_once()

    def test_delete_batch_large_list(self):
        """Тест: batch-удаление большого списка"""
        from loader.loader import delete_existing_objects

        mock_client = Mock()
        object_names = [f"Object{i}" for i in range(300)]  # > 256

        count = delete_existing_objects(mock_client, "test", object_names)

        assert count == 300
        # Должно быть 2 вызова (256 + 44)
        assert mock_client.delete.call_count == 2
