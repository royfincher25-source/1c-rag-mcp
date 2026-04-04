import logging
import os
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd
import requests
import streamlit as st
from config import (COLLECTION_NAME, EMBEDDING_BATCH_SIZE,
                    EMBEDDING_SERVICE_URL, QDRANT_HOST, QDRANT_PORT,
                    ROW_BATCH_SIZE)
from dedup import DedupReport, analyze_duplicates, format_dedup_report
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from qdrant_client.models import Filter

# Настройка логирования
logger = logging.getLogger(__name__)


# Инициализация клиента Qdrant (кэширование в Streamlit)
@st.cache_resource
def get_qdrant_client():
    return QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)


def get_embedding_service_info() -> Optional[Dict]:
    """Получение информации о сервисе эмбеддингов"""
    try:
        response = requests.get(f"{EMBEDDING_SERVICE_URL}/model-info")
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Ошибка получения информации о модели: {response.status_code}")
            logger.error(f"Embedding service model-info returned status {response.status_code}")
            return None
    except requests.RequestException as e:
        st.error(f"Не удается подключиться к сервису эмбеддингов: {e}")
        logger.error(f"Failed to connect to embedding service: {e}")
        return None


def generate_embeddings_via_service(texts: List[str]) -> Optional[List[List[float]]]:
    """Генерация эмбеддингов через внешний сервис"""
    if not texts:
        st.error("Список текстов пуст")
        logger.warning("Empty texts list passed to generate_embeddings_via_service")
        return None

    try:
        payload = {"texts": texts, "task": "retrieval.passage"}

        response = requests.post(
            f"{EMBEDDING_SERVICE_URL}/embed",
            json=payload,
            headers={"Content-Type": "application/json"},
        )

        if response.status_code == 200:
            result = response.json()
            embeddings = result.get("embeddings")
            if embeddings is None:
                st.error("Сервис эмбеддингов не вернул данные")
                logger.error("Embedding service returned None for embeddings")
                return None
            return embeddings
        else:
            st.error(f"Ошибка генерации эмбеддингов: {response.status_code}")
            logger.error(f"Embedding generation failed with status {response.status_code}")
            return None
    except requests.RequestException as e:
        st.error(f"Ошибка подключения к сервису эмбеддингов: {e}")
        logger.error(f"Connection error to embedding service: {e}")
        return None


def is_safe_path(base: Path, target: Path) -> bool:
    """Проверяет что target находится внутри base после разрешения всех symlinks."""
    try:
        base_resolved = base.resolve()
        target_resolved = target.resolve()
        target_resolved.relative_to(base_resolved)
        return True
    except (ValueError, RuntimeError):
        return False


def extract_zip_to_temp(zip_file) -> str:
    """Извлечение ZIP-архива во временную папку с защитой от Path Traversal/Zip Slip."""
    temp_dir = tempfile.mkdtemp()

    with zipfile.ZipFile(zip_file, "r") as zip_ref:
        # Проверка всех путей на безопасность (защита от Zip Slip)
        for member in zip_ref.namelist():
            # Защита от null bytes
            if "\x00" in member:
                raise ValueError(f"Null byte detected in zip path: {member!r}")

            member_path = os.path.realpath(os.path.join(temp_dir, member))
            # Проверяем что путь находится внутри temp_dir
            if not member_path.startswith(os.path.realpath(temp_dir) + os.sep):
                raise ValueError(f"Unsafe zip path detected: {member}")

        zip_ref.extractall(temp_dir)
        logger.info(f"ZIP архив извлечён во временную директорию: {temp_dir}")

    return temp_dir


def load_markdown_content(file_path: str, base_path: str) -> str:
    """Загрузка содержимого markdown файла с защитой от path traversal."""
    try:
        base = Path(base_path).resolve()
        # Нормализуем путь (защита от Unicode normalization attacks)
        target = (base / file_path).resolve()

        # Используем безопасную проверку пути
        if not is_safe_path(base, target):
            logger.error(f"Path traversal attempt detected: {file_path}")
            return ""

        with open(target, "r", encoding="utf-8") as file:
            return file.read()
    except (FileNotFoundError, UnicodeDecodeError, PermissionError, OSError) as e:
        logger.error(f"Ошибка при чтении файла {file_path}: {e}")
        return ""


def process_csv_batch(
    csv_rows: pd.DataFrame, 
    base_path: str
) -> Tuple[List[str], List[str], List[Dict[str, str]]]:
    """Обработка батча строк CSV с созданием двух векторов на объект"""
    object_name_texts = []
    friendly_name_texts = []
    metadatas = []

    for _, row in csv_rows.iterrows():
        object_name = row["Имя объекта"]
        object_type = row["Тип объекта"]
        synonym = row["Синоним"]
        file_name = row["Файл"]

        # Загружаем содержимое markdown файла
        doc = load_markdown_content(file_name, base_path)
        metadata = {
            "object_name": object_name,
            "object_type": object_type,
            "doc": doc,
            "file_name": file_name,
        }

        # Создаем два типа текстов для векторизации:
        # 1. object_name - точное полное имя объекта как в терминах 1С
        object_name_text = object_name

        # 2. friendly_name - более удобное для чтения имя
        friendly_name_text = f"{object_type}: {synonym}"

        object_name_texts.append(object_name_text)
        friendly_name_texts.append(friendly_name_text)
        metadatas.append(metadata)

    return object_name_texts, friendly_name_texts, metadatas


def generate_embeddings_batch(
    texts: List[str],
    batch_info_text,
    embedding_progress_bar
) -> Optional[List[List[float]]]:
    """Генерация эмбеддингов батчами через внешний сервис.

    Оптимизация: дедупликация текстов чтобы не генерировать одинаковые эмбеддинги.
    """
    all_embeddings = []

    # Дедупликация текстов — не генерируем одинаковые эмбеддинги дважды
    unique_texts = list(dict.fromkeys(texts))  # Сохраняем порядок, убираем дубли
    text_to_indices: Dict[str, List[int]] = {}
    for i, t in enumerate(texts):
        text_to_indices.setdefault(t, []).append(i)

    total_embedding_batches = (
        len(unique_texts) + EMBEDDING_BATCH_SIZE - 1
    ) // EMBEDDING_BATCH_SIZE

    # Кэш эмбеддингов для уникальных текстов
    embeddings_cache: Dict[str, List[float]] = {}

    for i in range(0, len(unique_texts), EMBEDDING_BATCH_SIZE):
        batch_texts = unique_texts[i : i + EMBEDDING_BATCH_SIZE]
        current_batch = i // EMBEDDING_BATCH_SIZE + 1

        batch_info_text.write(
            f"Обработано {current_batch} батчей ембеддингов из {total_embedding_batches} ({len(batch_texts)} текстов)"
        )
        embedding_progress_bar.progress(current_batch / total_embedding_batches)

        # Генерируем эмбеддинги через внешний сервис
        batch_embeddings = generate_embeddings_via_service(batch_texts)
        if batch_embeddings is None:
            st.error("Ошибка генерации эмбеддингов")
            logger.error("Embedding generation failed for batch")
            return None

        # Сохраняем в кэш
        for text, emb in zip(batch_texts, batch_embeddings):
            embeddings_cache[text] = emb

    # Восстанавливаем порядок по оригинальным текстам
    for text in texts:
        all_embeddings.append(embeddings_cache[text])

    return all_embeddings


def upload_to_qdrant(
    object_name_embeddings: List[List[float]],
    friendly_name_embeddings: List[List[float]],
    object_name_texts: List[str],
    friendly_name_texts: List[str],
    metadatas: List[Dict[str, str]],
    client: QdrantClient,
    collection_name: str,
) -> None:
    """Загрузка в Qdrant с двумя типами векторов"""
    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector={
                "object_name": object_name_embedding,
                "friendly_name": friendly_name_embedding,
            },
            payload={
                "friendly_name": friendly_name_text,
                **metadata,
            },
        )
        for object_name_embedding, friendly_name_embedding, friendly_name_text, metadata in zip(
            object_name_embeddings,
            friendly_name_embeddings,
            friendly_name_texts,
            metadatas,
        )
    ]

    client.upsert(collection_name=collection_name, points=points)
    logger.info(f"Загружено {len(points)} точек в коллекцию {collection_name}")


def delete_existing_objects(
    client: QdrantClient,
    collection_name: str,
    object_names: List[str],
) -> int:
    """
    Удалить существующие точки по списку object_name.

    Использует filter с match.any для batch-удаления.
    Qdrant поддерживает до 256 значений в match.any за один запрос.

    Returns:
        Количество удалённых точек
    """
    if not object_names:
        return 0

    deleted_count = 0
    batch_size = 256  # Ограничение Qdrant для match.any

    for i in range(0, len(object_names), batch_size):
        batch = object_names[i:i + batch_size]

        filter_query = Filter(
            must=[
                {"key": "object_name", "match": {"any": batch}}
            ]
        )

        client.delete(
            collection_name=collection_name,
            points_selector=filter_query,
        )
        deleted_count += len(batch)
        logger.info(f"Удалено {len(batch)} точек для обновления")

    return deleted_count


def process_files(
    zip_file,
    collection_name: str,
    dedup_mode: str = "auto",
) -> bool:
    """
    Основная функция обработки файлов

    Args:
        zip_file: ZIP файл с архивом
        collection_name: Имя коллекции Qdrant
        dedup_mode: Режим дедупликации
            - "auto": анализировать и показать отчёт (UI решает)
            - "skip": пропускать дубли
            - "update": обновлять дубли (удалить старое, загрузить новое)
            - "all": загружать всё без проверки (legacy)

    Returns:
        True если успешно, False иначе
    """
    temp_dir = None
    try:
        logger.info(f"Начало обработки коллекции: {collection_name} (dedup: {dedup_mode})")

        # Извлечение ZIP-архива
        st.write("Извлечение ZIP-архива...")
        temp_dir = extract_zip_to_temp(zip_file)

        # Поиск файла objects.csv в извлеченной папке
        csv_path = None
        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                if file.lower() == "objects.csv":
                    csv_path = os.path.join(root, file)
                    break
            if csv_path:
                break

        if not csv_path:
            st.error("Файл objects.csv не найден в архиве")
            logger.error("objects.csv not found in ZIP archive")
            return False

        # Инициализация клиентов
        client = get_qdrant_client()

        # Проверяем доступность сервиса эмбеддингов
        st.write("Проверка подключения к сервису эмбеддингов...")
        embedding_info = get_embedding_service_info()
        if not embedding_info:
            st.error(
                "Не удается подключиться к сервису эмбеддингов. Убедитесь, что сервис запущен на http://localhost:5000"
            )
            return False

        st.write(
            f"Подключен к сервису эмбеддингов. Модель: {embedding_info.get('model_name', 'unknown')}, размерность: {embedding_info.get('dimensions', 'unknown')}"
        )

        # Обновляем размерность на основе информации от сервиса
        dimensions = embedding_info.get("dimensions", 384)

        # Проверка коллекции
        if client.collection_exists(collection_name):
            collection_info = client.get_collection(collection_name)
            if collection_info.points_count > 0:
                if st.session_state.get("overwrite_collection", True):
                    st.write(f"🗑️ Удаление существующей коллекции {collection_name} с {collection_info.points_count:,} записями...")
                    client.delete_collection(collection_name)
                    st.write("✅ Коллекция удалена.")

                    st.write(f"📦 Создание новой коллекции {collection_name}...")
                    client.create_collection(
                        collection_name=collection_name,
                        vectors_config={
                            "object_name": VectorParams(size=dimensions, distance=Distance.COSINE, on_disk=True),
                            "friendly_name": VectorParams(size=dimensions, distance=Distance.COSINE, on_disk=True),
                        },
                    )
                    st.write("✅ Коллекция создана.")
                    # Коллекция пересоздана — дублей нет
                    dedup_report = None
                else:
                    st.write(f"✅ Добавление данных в существующую коллекцию {collection_name} ({collection_info.points_count:,} записей)...")
                    # Режим добавления — проверяем дубли
                    dedup_report = None  # Будет создан после чтения CSV
            else:
                # Коллекция существует но пустая
                dedup_report = None
        else:
            # Создаём новую коллекцию
            st.write(f"📦 Создание новой коллекции {collection_name}...")
            client.create_collection(
                collection_name=collection_name,
                vectors_config={
                    "object_name": VectorParams(size=dimensions, distance=Distance.COSINE, on_disk=True),
                    "friendly_name": VectorParams(size=dimensions, distance=Distance.COSINE, on_disk=True),
                },
            )
            st.write("✅ Коллекция создана.")
            dedup_report = None

        # Чтение CSV файла
        try:
            df = pd.read_csv(csv_path, encoding="utf-8", sep=";", quotechar='"')
            st.write(f"Загружен CSV файл с {len(df)} строками")

            required_columns = ["Имя объекта", "Тип объекта", "Синоним", "Файл"]
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                st.error(f"Отсутствуют колонки: {missing_columns}")
                return False

        except (
            pd.errors.EmptyDataError,
            pd.errors.ParserError,
            FileNotFoundError,
            IOError,
        ) as e:
            st.error(f"Ошибка при чтении CSV файла: {e}")
            return False

        # ─── Дедупликация ───
        if dedup_report is None and not st.session_state.get("overwrite_collection", True):
            # Анализируем дубли только если не пересоздаём коллекцию
            dedup_report = analyze_duplicates(client, collection_name, df)

            if dedup_report.has_duplicates and dedup_mode != "all":
                # Показываем отчёт в UI (делается в main)
                # Здесь просто логируем
                logger.info(
                    f"Дедупликация: {dedup_report.skip_count} дублей, "
                    f"{dedup_report.upload_count} новых записей"
                )

                # Применяем стратегию
                if dedup_mode == "update":
                    # Удаляем старые версии дублей
                    dup_names = list(dedup_report.duplicate_object_names)
                    if dup_names:
                        st.write(f"🔄 Обновление {len(dup_names)} существующих объектов...")
                        deleted = delete_existing_objects(
                            client, collection_name, dup_names
                        )
                        st.write(f"✅ Удалено {deleted} старых версий")
                        # Загружаем все строки (старые удалены)
                        df = dedup_report.rows_to_upload.copy()
                elif dedup_mode == "skip":
                    # Пропускаем дубли
                    st.write(f"⏭️ Пропуск {dedup_report.skip_count} дублей...")
                    df = dedup_report.rows_to_upload.copy()
                # dedup_mode == "auto" → UI уже показал отчёт, пользователь выбрал
                # По умолчанию в auto = skip (безопасно)
                elif st.session_state.get("dedup_action") == "update":
                    dup_names = list(dedup_report.duplicate_object_names)
                    if dup_names:
                        st.write(f"🔄 Обновление {len(dup_names)} существующих объектов...")
                        deleted = delete_existing_objects(
                            client, collection_name, dup_names
                        )
                        st.write(f"✅ Удалено {deleted} старых версий")
                        df = dedup_report.rows_to_upload.copy()
                else:
                    # skip по умолчанию
                    df = dedup_report.rows_to_upload.copy()
            elif dedup_mode == "all":
                # Без дедупликации — загружаем всё
                pass

        total_rows = len(df)
        if total_rows == 0:
            st.info("Нет данных для загрузки (все объекты уже существуют в коллекции)")
            return True

        total_points_processed = 0

        # Создаем общий прогресс-бар для обработки строк CSV
        csv_progress_text = st.empty()
        overall_progress = st.progress(0)

        # Создаем прогресс-бар для генерации эмбеддингов
        batch_info_text = st.empty()
        embedding_progress = st.progress(0)

        # Обработка строк CSV батчами
        for i in range(0, total_rows, ROW_BATCH_SIZE):
            row_batch = df.iloc[i : i + ROW_BATCH_SIZE]
            current_batch_num = i // ROW_BATCH_SIZE + 1
            total_batches = (total_rows + ROW_BATCH_SIZE - 1) // ROW_BATCH_SIZE

            rows_processed = min(i + ROW_BATCH_SIZE, total_rows)
            csv_progress_text.write(
                f"Обработка строк CSV: {rows_processed}/{total_rows} (батч строк {current_batch_num}/{total_batches})"
            )
            overall_progress.progress(rows_processed / total_rows)

            # Обработка текста
            object_name_texts, friendly_name_texts, metadatas = process_csv_batch(
                row_batch, temp_dir
            )

            if not object_name_texts:
                st.warning("Нет текстов для обработки в этом батче")
                continue

            # Генерация эмбеддингов для object_name
            object_name_embeddings = generate_embeddings_batch(
                object_name_texts, batch_info_text, embedding_progress
            )

            if object_name_embeddings is None:
                st.error(
                    "Ошибка генерации эмбеддингов для object_name, прерываем обработку"
                )
                return False

            # Генерация эмбеддингов для friendly_name
            friendly_name_embeddings = generate_embeddings_batch(
                friendly_name_texts, batch_info_text, embedding_progress
            )

            if friendly_name_embeddings is None:
                st.error(
                    "Ошибка генерации эмбеддингов для friendly_name, прерываем обработку"
                )
                return False

            # Загрузка в Qdrant
            upload_to_qdrant(
                object_name_embeddings,
                friendly_name_embeddings,
                object_name_texts,
                friendly_name_texts,
                metadatas,
                client,
                collection_name,
            )

            total_points_processed += len(object_name_texts)

        st.success(
            f"Обработка завершена! Всего загружено {total_points_processed} записей в коллекцию {collection_name}"
        )
        logger.info(f"Обработка завершена успешно. Загружено {total_points_processed} записей")
        return True

    except (zipfile.BadZipFile, IOError, OSError) as e:
        st.error(f"Ошибка при обработке файлов: {e}")
        logger.error(f"Ошибка при обработке файлов: {e}", exc_info=True)
        return False

    finally:
        if temp_dir and os.path.exists(temp_dir):
            st.write("Очистка временных файлов...")
            shutil.rmtree(temp_dir)
            st.write("Временные файлы удалены.")


def main():
    st.title("Загрузка данных в Qdrant")
    st.write("Загрузите ZIP-архив с markdown файлами и файлом objects.csv")

    # Поле для ввода имени коллекции
    collection_name = st.text_input(
        "Имя коллекции Qdrant",
        value=COLLECTION_NAME,
        help="Введите имя коллекции, в которую будут загружены данные",
    )

    if not collection_name.strip():
        st.error("Пожалуйста, введите имя коллекции")
        collection_name = COLLECTION_NAME

    # Загрузка файлов
    zip_file = st.file_uploader(
        "Выберите ZIP архив",
        type=["zip"],
        help="Архив должен содержать markdown файлы и файл objects.csv",
    )

    # ─── Режим работы с коллекцией ───
    # По умолчанию — добавление с проверкой дублей
    collection_mode = st.radio(
        "Режим работы с коллекцией:",
        ["Добавить в существующую", "Заменить коллекцию"],
        help="Добавить — проверит дубли и загрузит только новые. Заменить — удалит старую коллекцию и создаст новую."
    )

    st.session_state.overwrite_collection = (collection_mode == "Заменить коллекцию")

    # ─── Автоматический анализ дублей ───
    dedup_report = None
    dedup_mode = "skip"  # По умолчанию — пропускать дубли
    analysis_done = False

    if zip_file is not None and not st.session_state.get("overwrite_collection", False):
        # Автоматически анализируем дубли при загрузке файла
        with st.spinner("🔍 Анализ дублей..."):
            try:
                import tempfile
                import zipfile as zf_module

                tmp_dir = tempfile.mkdtemp()
                tmp_path = os.path.join(tmp_dir, "upload.zip")
                with open(tmp_path, "wb") as f:
                    f.write(zip_file.getbuffer())

                client = get_qdrant_client()

                with zf_module.ZipFile(tmp_path, "r") as zf:
                    csv_entry = None
                    for name in zf.namelist():
                        if name.lower().endswith("objects.csv"):
                            csv_entry = name
                            break

                    if csv_entry:
                        import io
                        csv_data = zf.read(csv_entry)
                        df = pd.read_csv(io.BytesIO(csv_data), encoding="utf-8", sep=";", quotechar='"')

                        required = ["Имя объекта", "Тип объекта", "Синоним", "Файл"]
                        missing = [c for c in required if c not in df.columns]
                        if missing:
                            st.error(f"Отсутствуют колонки: {missing}")
                        elif client.collection_exists(collection_name):
                            coll_info = client.get_collection(collection_name)
                            points_count = coll_info.points_count
                            st.info(f"📦 Коллекция '{collection_name}': **{points_count:,}** записей")

                            dedup_report = analyze_duplicates(client, collection_name, df)
                            st.session_state.dedup_report = dedup_report
                            analysis_done = True

                            if dedup_report.has_duplicates:
                                st.success(
                                    f"✅ Найдено: **{dedup_report.upload_count}** новых, "
                                    f"⏭️ будет пропущено **{dedup_report.skip_count}** дублей"
                                )

                                dedup_mode = st.radio(
                                    "Действие для дублей:",
                                    [
                                        ("⏭️ Пропустить дубли (загрузить только новые)", "skip"),
                                        ("🔄 Обновить дубли (удалить старые, загрузить новые)", "update"),
                                    ],
                                    index=0,
                                )
                                dedup_mode = dedup_mode[1]
                            else:
                                st.success("✅ Дублей не найдено — все данные будут загружены")
                        else:
                            st.info("📦 Коллекция не существует — все данные будут загружены")
                    else:
                        st.error("Файл objects.csv не найден в архиве")

                shutil.rmtree(tmp_dir, ignore_errors=True)

            except Exception as e:
                st.error(f"Ошибка анализа дублей: {e}")
                logger.error(f"Dedup analysis error: {e}", exc_info=True)

    # Кнопка запуска обработки
    if st.button("Начать обработку", type="primary"):
        if zip_file is None:
            st.error("Пожалуйста, загрузите ZIP архив")
        elif not collection_name.strip():
            st.error("Пожалуйста, введите имя коллекции")
        else:
            try:
                with st.spinner("Обработка файлов..."):
                    success = process_files(zip_file, collection_name.strip(), dedup_mode)
                    if success:
                        st.balloons()
            except KeyboardInterrupt:
                st.warning("⚠️ Загрузка прервана пользователем")
                st.info("Частично загруженные данные могут остаться в коллекции")
            except Exception as e:
                st.error(f"❌ Ошибка при загрузке: {str(e)}")
                st.exception(e)


if __name__ == "__main__":
    main()
