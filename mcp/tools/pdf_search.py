"""MCP инструменты поиска в PDF-документации 1С"""

import logging
from typing import Dict, List, Optional

from fastmcp.server.dependencies import get_http_headers

from config import COLLECTION_NAME, DEFAULT_SEARCH_LIMIT
from services.embedding import get_query_embedding
from services.qdrant import qdrant_service
from utils.formatters import format_pdf_search_results

logger = logging.getLogger(__name__)


def get_pdf_sources(collection_name: str, limit: int = 20) -> List[str]:
    """Получает список уникальных PDF файлов в коллекции."""
    try:
        all_records, _ = qdrant_service.client.scroll(
            collection_name=collection_name,
            limit=limit * 10,
            with_payload=["source_file"],
            with_vectors=False,
        )

        sources = set()
        for record in all_records:
            if record.payload:
                source = record.payload.get("source_file")
                if source:
                    sources.add(source)

        return sorted(list(sources))[:limit]
    except Exception:
        return []


def search_pdf_docs(
    query: str,
    source_file: Optional[str] = None,
    chapter: Optional[str] = None,
    limit: int = DEFAULT_SEARCH_LIMIT,
) -> str:
    """Поиск в PDF-документации 1С (книги, руководства, статьи)."""
    try:
        headers = get_http_headers()
        collection_name = headers.get("x-collection-name") or COLLECTION_NAME

        if not qdrant_service.client.collection_exists(collection_name):
            return f"Ошибка: коллекция '{collection_name}' не существует в Qdrant."

        query_embedding = get_query_embedding(query)

        results = qdrant_service.search_pdf(
            query_embedding=query_embedding,
            collection_name=collection_name,
            source_file=source_file,
            chapter=chapter,
            limit=limit,
        )

        return format_pdf_search_results(results, query, source_file or "", chapter or "")

    except Exception as e:
        return f"Ошибка при поиске в PDF-документации: {str(e)}"


def search_cross_reference(
    topic: str,
    sources: Optional[List[str]] = None,
    limit_per_source: int = 3,
) -> str:
    """Кросс-ссылки по теме из нескольких книг/источников."""
    try:
        headers = get_http_headers()
        collection_name = headers.get("x-collection-name") or COLLECTION_NAME

        if not qdrant_service.client.collection_exists(collection_name):
            return f"Ошибка: коллекция '{collection_name}' не существует в Qdrant."

        if sources is None:
            all_sources = get_pdf_sources(collection_name)
            if not all_sources:
                return "В коллекции не найдено PDF-документов."
            sources = all_sources[:5]

        results_by_source: Dict[str, List[Dict]] = {}

        for source_file in sources:
            query_embedding = get_query_embedding(f"{topic} {source_file}")

            search_results = qdrant_service.search_cross_reference(
                query_embedding=query_embedding,
                collection_name=collection_name,
                source_file=source_file,
                limit=limit_per_source,
            )

            if search_results:
                results_by_source[source_file] = search_results

        from utils.formatters import format_cross_reference_results

        return format_cross_reference_results(results_by_source, topic)

    except Exception as e:
        return f"Ошибка при поиске кросс-ссылок: {str(e)}"


def get_pdf_metadata(source_file: str) -> str:
    """Получение метаданных PDF книги (главы, разделы, количество страниц)."""
    try:
        headers = get_http_headers()
        collection_name = headers.get("x-collection-name") or COLLECTION_NAME

        if not qdrant_service.client.collection_exists(collection_name):
            return f"Ошибка: коллекция '{collection_name}' не существует в Qdrant."

        all_records, _ = qdrant_service.client.scroll(
            collection_name=collection_name,
            limit=1000,
            with_payload=["chapter", "section", "page_start", "page_end"],
            with_vectors=False,
        )

        filtered = [
            r.payload for r in all_records
            if r.payload and r.payload.get("source_file") == source_file
        ]

        if not filtered:
            return f"PDF файл '{source_file}' не найден в коллекции."

        chapters = set()
        sections = set()
        min_page = float("inf")
        max_page = 0

        for payload in filtered:
            chapter = payload.get("chapter", "")
            section = payload.get("section", "")
            page_start = payload.get("page_start", 0)
            page_end = payload.get("page_end", 0)

            if chapter:
                chapters.add(chapter)
            if section:
                sections.add(section)
            if page_start:
                min_page = min(min_page, page_start)
            if page_end:
                max_page = max(max_page, page_end)

        result = [
            f"\U0001f4d6 Метаданные PDF: {source_file}",
            "",
            f"Количество чанков: {len(filtered)}",
            f"Страницы: {min_page if min_page != float('inf') else 'н/д'} - {max_page}",
            f"Уникальных глав: {len(chapters)}",
            f"Уникальных разделов: {len(sections)}",
            "",
            "\U0001f4da Главы:",
        ]

        for chapter in sorted(chapters)[:20]:
            result.append(f"  - {chapter}")

        if len(chapters) > 20:
            result.append(f"  ... и ещё {len(chapters) - 20}")

        return "\n".join(result)

    except Exception as e:
        return f"Ошибка получения метаданных PDF: {str(e)}"
