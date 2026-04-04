"""
Модуль дедупликации для Loader

Определяет какие данные из загружаемого ZIP-архива уже существуют
в коллекции Qdrant, используя `file_name` и `object_name` из payload.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd
from qdrant_client import QdrantClient

logger = logging.getLogger(__name__)

# Сколько точек загружать за один scroll (ограничение Qdrant)
_SCROLL_BATCH = 1000


@dataclass
class DedupReport:
    """Отчёт о дублях в загружаемых данных"""

    total_csv_rows: int = 0
    unique_files_in_csv: Set[str] = field(default_factory=set)
    existing_files_in_collection: Set[str] = field(default_factory=set)

    # Файлы которые уже есть в коллекции (полное пересечение)
    duplicate_files: Set[str] = field(default_factory=set)

    # Файлы которые новые (нет в коллекции)
    new_files: Set[str] = field(default_factory=set)

    # object_name из дублирующихся файлов
    duplicate_object_names: Set[str] = field(default_factory=set)

    # object_name из новых файлов
    new_object_names: Set[str] = field(default_factory=set)

    # Строки CSV классифицированы
    rows_to_skip: pd.DataFrame = field(default_factory=pd.DataFrame)
    rows_to_upload: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def has_duplicates(self) -> bool:
        return len(self.duplicate_files) > 0

    @property
    def skip_count(self) -> int:
        return len(self.rows_to_skip)

    @property
    def upload_count(self) -> int:
        return len(self.rows_to_upload)


def get_existing_files_in_collection(
    client: QdrantClient,
    collection_name: str,
) -> Set[str]:
    """Получить множество уникальных file_name из коллекции Qdrant."""
    existing_files: Set[str] = set()
    offset = None
    total_scrolled = 0
    batch_count = 0

    while True:
        try:
            records, next_offset = client.scroll(
                collection_name=collection_name,
                limit=_SCROLL_BATCH,
                offset=offset,
                with_payload=True,  # Получаем весь payload для надёжности
                with_vectors=False,
            )
        except Exception as e:
            logger.error(f"Ошибка при scroll коллекции '{collection_name}': {e}")
            break

        batch_count += 1
        total_scrolled += len(records)
        logger.info(
            f"Scroll batch {batch_count}: {len(records)} записей "
            f"(всего: {total_scrolled}), next_offset: {next_offset}"
        )

        for record in records:
            if record.payload:
                fn = record.payload.get("file_name")
                if fn:
                    existing_files.add(fn)
            else:
                logger.warning(f"Запись без payload, id={record.id}")

        offset = next_offset
        if next_offset is None:
            break
        if len(records) < _SCROLL_BATCH:
            break

    logger.info(
        f"Проскроллено {total_scrolled} записей за {batch_count} батчей, "
        f"найдено {len(existing_files)} уникальных файлов в коллекции '{collection_name}'"
    )
    return existing_files


def get_existing_object_names_for_files(
    client: QdrantClient,
    collection_name: str,
    file_names: Set[str],
) -> Set[str]:
    """Получить множество object_name для указанных файлов из коллекции."""
    if not file_names:
        return set()

    existing_names: Set[str] = set()
    offset = None

    while True:
        try:
            records, next_offset = client.scroll(
                collection_name=collection_name,
                limit=_SCROLL_BATCH,
                offset=offset,
                with_payload=True,  # Получаем весь payload
                with_vectors=False,
            )
        except Exception as e:
            logger.error(f"Ошибка при scroll для object_names: {e}")
            break

        for record in records:
            if record.payload:
                fn = record.payload.get("file_name")
                if fn in file_names:
                    obj = record.payload.get("object_name")
                    if obj:
                        existing_names.add(obj)

        offset = next_offset
        if next_offset is None or len(records) < _SCROLL_BATCH:
            break

    return existing_names


def analyze_duplicates(
    client: QdrantClient,
    collection_name: str,
    df: pd.DataFrame,
) -> DedupReport:
    """
    Анализ дублей в CSV относительно коллекции Qdrant.

    Определяет:
    - Какие файлы из CSV уже есть в коллекции
    - Какие object_name из этих файлов уже существуют
    - Какие строки нужно пропустить, какие загрузить

    Args:
        client: Qdrant клиент
        collection_name: Имя коллекции
        df: DataFrame из objects.csv

    Returns:
        DedupReport с полной информацией о дублях
    """
    report = DedupReport(total_csv_rows=len(df))

    # 1. Уникальные файлы в CSV
    report.unique_files_in_csv = set(df["Файл"].unique())
    logger.info(f"В ZIP архиве {len(report.unique_files_in_csv)} уникальных файлов")

    # 2. Что уже есть в коллекции
    if not client.collection_exists(collection_name):
        # Коллекция пустая — всё новое
        report.new_files = report.unique_files_in_csv.copy()
        report.rows_to_upload = df.copy()
        logger.info("Коллекция не существует — все данные новые")
        return report

    report.existing_files_in_collection = get_existing_files_in_collection(
        client, collection_name
    )

    # 3. Пересечение — дублирующиеся файлы
    report.duplicate_files = report.unique_files_in_csv & report.existing_files_in_collection
    report.new_files = report.unique_files_in_csv - report.existing_files_in_collection

    logger.info(
        f"Дубли файлов: {len(report.duplicate_files)}, "
        f"Новые файлы: {len(report.new_files)}"
    )

    if not report.duplicate_files:
        # Нет дублей — всё загружаем
        report.rows_to_upload = df.copy()
        report.new_object_names = set(df["Имя объекта"].unique())
        return report

    # 4. Для дублирующихся файлов — какие object_name уже есть
    report.duplicate_object_names = get_existing_object_names_for_files(
        client, collection_name, report.duplicate_files
    )

    # 5. Классифицируем строки
    # Строки из новых файлов → сразу на загрузку
    new_files_mask = df["Файл"].isin(report.new_files)
    df_new = df[new_files_mask].copy()
    report.rows_to_upload = df_new
    report.new_object_names = set(df_new["Имя объекта"].unique()) if len(df_new) > 0 else set()

    # Строки из дублирующихся файлов → проверяем по object_name
    dup_files_mask = df["Файл"].isin(report.duplicate_files)
    df_dup_files = df[dup_files_mask].copy()

    if len(df_dup_files) > 0:
        # object_name которые уже есть → skip
        is_dup = df_dup_files["Имя объекта"].isin(report.duplicate_object_names)
        report.rows_to_skip = df_dup_files[is_dup]
        # object_name которых нет → update (загрузим поверх)
        df_new_in_dup_files = df_dup_files[~is_dup]
        if len(df_new_in_dup_files) > 0:
            report.rows_to_upload = pd.concat(
                [report.rows_to_upload, df_new_in_dup_files], ignore_index=True
            )

    logger.info(
        f"Дедупликация: {report.skip_count} пропустить, "
        f"{report.upload_count} загрузить "
        f"(из {report.total_csv_rows} всего)"
    )

    return report


def format_dedup_report(report: DedupReport) -> str:
    """Форматирует отчёт о дублях для отображения в UI"""
    lines = []

    lines.append(f"📊 **Анализ дублей:**")
    lines.append(f"- Всего строк в CSV: **{report.total_csv_rows}**")
    lines.append(f"- Уникальных файлов в архиве: **{len(report.unique_files_in_csv)}**")
    lines.append(f"- Файлов уже в коллекции: **{len(report.duplicate_files)}**")
    lines.append(f"- Новых файлов: **{len(report.new_files)}**")
    lines.append("")

    if report.duplicate_files:
        lines.append("⚠️ **Файлы с дублями:**")
        for fn in sorted(report.duplicate_files):
            lines.append(f"  - `{fn}`")
        lines.append("")

        if report.skip_count > 0:
            lines.append(f"🔴 Будет пропущено (уже есть): **{report.skip_count}** объектов")
        if report.upload_count > 0:
            lines.append(f"🟢 Будет загружено (новые): **{report.upload_count}** объектов")
    else:
        lines.append("✅ Дублей не найдено — все данные новые")

    lines.append("")
    return "\n".join(lines)
