"""Pydantic модели для MCP сервера 1C RAG"""

from typing import Optional

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    """Модель запроса для поиска в документации 1С"""

    query: str = Field(
        min_length=1,
        max_length=500,
        strip_whitespace=True,
        description="Поисковый запрос",
    )
    object_type: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Фильтр по типу объекта",
    )
    limit: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Максимальное количество результатов",
    )
    use_multivector: bool = Field(
        default=True,
        description="Использовать мультивекторный поиск",
    )


class SearchResultItem(BaseModel):
    """Элемент результата поиска"""

    score: float
    object_name: str
    object_type: str
    description: str


class PDFSearchRequest(BaseModel):
    """Модель запроса для поиска в PDF-документации"""

    query: str = Field(
        min_length=1,
        max_length=500,
        strip_whitespace=True,
        description="Поисковый запрос",
    )
    source_file: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Фильтр по имени файла",
    )
    chapter: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Фильтр по главе/разделу",
    )
    limit: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Максимальное количество результатов",
    )


class CrossReferenceRequest(BaseModel):
    """Модель запроса для кросс-ссылок"""

    topic: str = Field(
        min_length=1,
        max_length=200,
        strip_whitespace=True,
        description="Тема для поиска",
    )
    sources: Optional[list[str]] = Field(
        default=None,
        description="Список имён файлов для поиска",
    )
    limit_per_source: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Максимум результатов из каждого источника",
    )
