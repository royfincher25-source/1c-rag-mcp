"""Сервис Qdrant — управление подключением к векторной БД"""

import logging
import threading
from typing import Any, Dict, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import Filter, Fusion, FusionQuery, Prefetch

from common.exceptions import QdrantError
from config import (
    COLLECTION_NAME,
    FRIENDLY_NAME_VECTOR,
    OBJECT_NAME_VECTOR,
    PREFETCH_LIMIT_MULTIPLIER,
    QDRANT_HOST,
    QDRANT_PORT,
)

logger = logging.getLogger(__name__)


class QdrantService:
    """Управление подключением к Qdrant с healthcheck и reconnect"""

    def __init__(self, host: str = QDRANT_HOST, port: int = QDRANT_PORT):
        self._host = host
        self._port = port
        self._client: Optional[QdrantClient] = None
        self._lock = threading.Lock()

    @property
    def client(self) -> QdrantClient:
        """Получить клиент Qdrant, создавая или пересоздавая при необходимости"""
        if self._client is None or not self._is_healthy():
            with self._lock:
                if self._client is None or not self._is_healthy():
                    self._connect()
        return self._client  # type: ignore[return-value]

    def _connect(self) -> None:
        """Создать новое подключение к Qdrant"""
        try:
            self._client = QdrantClient(
                host=self._host,
                port=self._port,
                timeout=10,
                prefer_grpc=False,
            )
            logger.info(f"Подключение к Qdrant: {self._host}:{self._port}")
        except Exception as e:
            raise QdrantError(f"Ошибка подключения к Qdrant: {e}")

    def _is_healthy(self) -> bool:
        """Проверить здоровье подключения к Qdrant"""
        if self._client is None:
            return False
        try:
            self._client.get_collections()
            return True
        except Exception:
            return False

    def shutdown(self) -> None:
        """Закрыть подключение к Qdrant"""
        with self._lock:
            self._client = None
            logger.info("Подключение к Qdrant закрыто")

    # ─── Операции поиска ───

    def rag_search(
        self,
        query_embedding: List[float],
        collection_name: str,
        object_type: Optional[str] = None,
        limit: int = 5,
        use_multivector: bool = True,
    ) -> List[Dict[str, Any]]:
        """Выполнение RAG-поиска с поддержкой мультивекторного поиска"""
        try:
            # Подготовка фильтра по типу объекта
            query_filter = None
            if object_type:
                query_filter = Filter(
                    must=[{"key": "object_type", "match": {"value": object_type}}]
                )

            if use_multivector:
                search_results = self.client.query_points(
                    collection_name=collection_name,
                    prefetch=[
                        Prefetch(
                            query=query_embedding,
                            using=OBJECT_NAME_VECTOR,
                            filter=query_filter,
                            limit=limit * PREFETCH_LIMIT_MULTIPLIER,
                        ),
                        Prefetch(
                            query=query_embedding,
                            using=FRIENDLY_NAME_VECTOR,
                            filter=query_filter,
                            limit=limit * PREFETCH_LIMIT_MULTIPLIER,
                        ),
                    ],
                    query=FusionQuery(fusion=Fusion.RRF),
                    limit=limit,
                )
            else:
                search_results = self.client.query_points(
                    collection_name=collection_name,
                    query=query_embedding,
                    using=FRIENDLY_NAME_VECTOR,
                    query_filter=query_filter,
                    limit=limit,
                )

            results = []
            for result in search_results.points:
                results.append({
                    "score": result.score,
                    "object_name": result.payload.get("object_name", ""),
                    "object_type": result.payload.get("object_type", ""),
                    "description": result.payload.get("doc", ""),
                })

            return results
        except QdrantError:
            raise
        except Exception as e:
            raise QdrantError(f"Ошибка поиска в документации: {str(e)}")

    def search_pdf(
        self,
        query_embedding: List[float],
        collection_name: str,
        source_file: Optional[str] = None,
        chapter: Optional[str] = None,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Поиск в PDF-документации с фильтрами"""
        try:
            must_filters = [
                {
                    "key": "object_type",
                    "match": {"prefix": "PDF_"},
                }
            ]

            if source_file:
                must_filters.append({
                    "key": "source_file",
                    "match": {"value": source_file},
                })

            if chapter:
                must_filters.append({
                    "key": "chapter",
                    "match": {"text": chapter},
                })

            query_filter = Filter(must=must_filters)

            search_results = self.client.query_points(
                collection_name=collection_name,
                prefetch=[
                    Prefetch(
                        query=query_embedding,
                        using=OBJECT_NAME_VECTOR,
                        filter=query_filter,
                        limit=limit * PREFETCH_LIMIT_MULTIPLIER,
                    ),
                    Prefetch(
                        query=query_embedding,
                        using=FRIENDLY_NAME_VECTOR,
                        filter=query_filter,
                        limit=limit * PREFETCH_LIMIT_MULTIPLIER,
                    ),
                ],
                query=FusionQuery(fusion=Fusion.RRF),
                limit=limit,
            )

            results = []
            for result in search_results.points:
                payload = result.payload or {}
                results.append({
                    "score": result.score,
                    "object_name": payload.get("object_name", ""),
                    "object_type": payload.get("object_type", ""),
                    "source_file": payload.get("source_file", ""),
                    "chapter": payload.get("chapter", ""),
                    "section": payload.get("section", ""),
                    "page_start": payload.get("page_start", 0),
                    "page_end": payload.get("page_end", 0),
                    "description": payload.get("doc", ""),
                })

            return results
        except Exception as e:
            raise QdrantError(f"Ошибка поиска в PDF: {str(e)}")

    def search_cross_reference(
        self,
        query_embedding: List[float],
        collection_name: str,
        source_file: str,
        limit: int = 3,
    ) -> List[Dict[str, Any]]:
        """Поиск кросс-ссылок в конкретном источнике"""
        try:
            query_filter = Filter(
                must=[
                    {"key": "source_file", "match": {"value": source_file}},
                    {"key": "object_type", "match": {"prefix": "PDF_"}},
                ]
            )

            search_results = self.client.query_points(
                collection_name=collection_name,
                query=query_embedding,
                using=FRIENDLY_NAME_VECTOR,
                query_filter=query_filter,
                limit=limit,
            )

            return [
                {
                    "score": r.score,
                    "chapter": (r.payload or {}).get("chapter", ""),
                    "section": (r.payload or {}).get("section", ""),
                    "page_start": (r.payload or {}).get("page_start", 0),
                    "description": (r.payload or {}).get("doc", "")[:200],
                }
                for r in search_results.points
            ]
        except Exception as e:
            raise QdrantError(f"Ошибка поиска кросс-ссылок: {str(e)}")


# Глобальный экземпляр сервиса
qdrant_service = QdrantService()
