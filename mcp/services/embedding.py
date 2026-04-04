"""Сервис эмбеддингов — получение векторов для запросов"""

import json
import logging
import threading
from functools import lru_cache
from typing import List, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from common.exceptions import EmbeddingServiceError
from config import (
    EMBEDDING_REQUEST_TIMEOUT,
    EMBEDDING_SERVICE_URL,
)

logger = logging.getLogger(__name__)

# Глобальный session для переиспользования HTTP соединений (thread-safe)
_http_session: Optional[requests.Session] = None
_http_session_lock = threading.Lock()

# Версия кэша для инвалидации
_embedding_cache_version: int = 1


def get_http_session() -> requests.Session:
    """Получить или создать HTTP session для пула соединений (thread-safe с double-checked locking)"""
    global _http_session
    if _http_session is None:
        with _http_session_lock:
            if _http_session is None:
                _http_session = requests.Session()
                _http_session.headers.update({"Content-Type": "application/json"})

                # Настройка retry стратегии для отказоустойчивости
                retry_strategy = Retry(
                    total=3,
                    backoff_factor=1,
                    status_forcelist=[429, 500, 502, 503, 504],
                    allowed_methods=["POST", "GET"],
                )
                adapter = HTTPAdapter(max_retries=retry_strategy)
                _http_session.mount("http://", adapter)
                _http_session.mount("https://", adapter)

                logger.info("HTTP session создан с retry стратегией")
    return _http_session


@lru_cache(maxsize=1000)
def get_query_embedding_cached(query: str, version: int) -> tuple[float, ...]:
    """Получение эмбеддинга для запроса с кэшированием.

    Возвращает tuple вместо list для хэшируемости в lru_cache.
    Параметр version позволяет инвалидировать кэш при смене модели.
    """
    payload = json.dumps({"texts": [query], "task": "retrieval.query"})
    session = get_http_session()
    try:
        response = session.post(
            f"{EMBEDDING_SERVICE_URL}/embed",
            data=payload,
            timeout=EMBEDDING_REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        return tuple(data["embeddings"][0])
    except requests.RequestException as e:
        raise EmbeddingServiceError(f"Ошибка получения эмбеддинга: {str(e)}")


def get_query_embedding(query: str) -> List[float]:
    """Получение эмбеддинга для запроса (обёртка над кэшируемой версией)"""
    return list(get_query_embedding_cached(query, _embedding_cache_version))


def invalidate_embedding_cache() -> None:
    """Инвалидировать кэш эмбеддингов (например, при смене модели)"""
    global _embedding_cache_version
    _embedding_cache_version += 1
    get_query_embedding_cached.cache_clear()
    logger.info(f"Кэш эмбеддингов инвалидирован (версия: {_embedding_cache_version})")
