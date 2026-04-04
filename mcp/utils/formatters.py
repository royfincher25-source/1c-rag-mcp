"""Утилиты форматирования для MCP сервера"""

from typing import Any, Dict, List


def format_search_results(
    results: List[Dict[str, Any]],
    query: str,
    collection_name: str,
    search_type: str = "мультивекторный (RRF)",
    filter_text: str = "",
) -> str:
    """
    Форматирует результаты поиска в строку

    Args:
        results: Список результатов поиска
        query: Поисковый запрос
        collection_name: Имя коллекции
        search_type: Тип поиска
        filter_text: Текст фильтра

    Returns:
        Отформатированная строка с результатами
    """
    if not results:
        return f"По запросу '{query}'{filter_text} ничего не найдено (коллекция: {collection_name}, поиск: {search_type})."

    formatted_results = []
    formatted_results.append(
        f"Результаты поиска по запросу: '{query}'{filter_text} (коллекция: {collection_name}, поиск: {search_type})\n"
    )

    for i, result in enumerate(results, 1):
        formatted_results.append(f"\nРезультат {i} (релевантность: {result['score']:.3f})")
        formatted_results.append(f"Объект: {result.get('object_name', 'Н/Д')}")
        formatted_results.append(f"Тип: {result.get('object_type', 'Н/Д')}")
        formatted_results.append("Описание:")
        formatted_results.append(f"{result.get('description', '')}")
        formatted_results.append("---")

    return "\n".join(formatted_results)


def format_pdf_search_results(
    results: List[Dict[str, Any]],
    query: str,
    source_file: str = "",
    chapter: str = "",
) -> str:
    """Форматирует результаты поиска в PDF-документации"""
    if not results:
        filter_parts = []
        if source_file:
            filter_parts.append(f"файл '{source_file}'")
        if chapter:
            filter_parts.append(f"глава '{chapter}'")
        filter_text = f" ({', '.join(filter_parts)})" if filter_parts else ""
        return f"По запросу '{query}'{filter_text} ничего не найдено в PDF-документации."

    formatted_results = []
    formatted_results.append(
        f"\U0001f4da Результаты поиска в PDF-документации по запросу: '{query}'\n"
    )

    for i, result in enumerate(results, 1):
        formatted_results.append(f"\n\U0001f4d6 Результат {i} (релевантность: {result['score']:.3f})")
        formatted_results.append(f"   Заголовок: {result['object_name']}")

        if result.get("source_file"):
            formatted_results.append(f"   Источник: {result['source_file']}")

        if result.get("chapter") or result.get("section"):
            parts = []
            if result["chapter"]:
                parts.append(result["chapter"])
            if result["section"]:
                parts.append(result["section"])
            formatted_results.append(f"   Раздел: {' - '.join(parts)}")

        if result.get("page_start") and result.get("page_end"):
            if result["page_start"] == result["page_end"]:
                formatted_results.append(f"   Страница: {result['page_start']}")
            else:
                formatted_results.append(f"   Страницы: {result['page_start']}-{result['page_end']}")

        formatted_results.append("   Содержание:")
        desc = result["description"][:500]
        if len(result["description"]) > 500:
            desc += "..."
        formatted_results.append(f"   {desc}")
        formatted_results.append("   ---")

    return "\n".join(formatted_results)


def format_cross_reference_results(
    results_by_source: Dict[str, List[Dict[str, Any]]],
    topic: str,
) -> str:
    """Форматирует результаты кросс-ссылок"""
    if not results_by_source:
        return f"По теме '{topic}' не найдено информации в доступных источниках."

    formatted = []
    formatted.append(f"\U0001f517 Кросс-ссылки по теме: '{topic}'\n")
    formatted.append(f"Найдено в {len(results_by_source)} источниках:\n")

    for source_file, results in results_by_source.items():
        formatted.append(f"\n\U0001f4d6 {source_file}:")
        for i, result in enumerate(results, 1):
            parts = []
            if result.get("chapter"):
                parts.append(result["chapter"])
            if result.get("section"):
                parts.append(result["section"])

            location = " - ".join(parts) if parts else "Без раздела"
            pages = f" (стр. {result['page_start']})" if result.get("page_start") else ""

            formatted.append(f"   {i}. {location}{pages}")
            formatted.append(f"      {result['description']}...")

    return "\n".join(formatted)


def format_collection_info(collection_name: str, collection_info: Any) -> str:
    """Форматирует информацию о коллекции Qdrant"""
    points_count = collection_info.points_count
    vectors_info = collection_info.config.params.vectors

    if isinstance(vectors_info, dict):
        vector_details = []
        for vector_name, vector_config in vectors_info.items():
            vector_details.append(
                f"  - {vector_name}: {vector_config.size} dim, {vector_config.distance}"
            )
        vectors_str = "\n".join(vector_details)
    else:
        vectors_str = (
            f"  - размер: {vectors_info.size}, расстояние: {vectors_info.distance}"
        )

    result = [
        f"Информация о коллекции: '{collection_name}'",
        f"Количество объектов: {points_count}",
        "Векторы:",
        vectors_str,
    ]

    return "\n".join(result)


def format_object_types(type_counts: Dict[str, int], total_objects: int, limit: int) -> str:
    """Форматирует список типов объектов с количеством"""
    sorted_types = sorted(type_counts.items(), key=lambda x: x[1], reverse=True)

    result = [
        f"Типы объектов в коллекции (всего: {total_objects}, показано: {len(sorted_types)})",
        "",
    ]

    for object_type, count in sorted_types:
        result.append(f"  {object_type}: {count} шт.")

    if total_objects >= limit:
        result.append(
            f"\nПримечание: показаны не все объекты (ограничение выборки: {limit})"
        )

    return "\n".join(result)


def format_collections_list(collections: List[Dict[str, Any]], default_collection: str) -> str:
    """Форматирует список коллекций"""
    result = [
        f"Доступные коллекции в Qdrant (всего: {len(collections)}):",
        "",
    ]

    for coll in collections:
        result.append(
            f"  \u2713 {coll['name']}: {coll['points_count']} объектов, {coll['vector_info']}"
        )

    result.append("")
    result.append(f"Коллекция по умолчанию: {default_collection}")

    return "\n".join(result)


def format_health_check(
    qdrant_status: str,
    qdrant_details: List[str],
    embedding_status: str,
    embedding_details: List[str],
    collections: List[Dict[str, Any]],
    overall_status: str,
    default_collection: str,
    embedding_service_url: str,
) -> str:
    """Форматирует результат проверки здоровья системы"""
    results = []

    results.append(f"Qdrant: {qdrant_status}")
    results.extend([f"  {d}" for d in qdrant_details])

    results.append(f"Embedding Service: {embedding_status}")
    results.extend([f"  {d}" for d in embedding_details])

    results.append("Коллекции:")
    if not collections:
        results.append("  Нет доступных коллекций")
    else:
        for coll in collections:
            results.append(f"  \u2713 {coll['name']}: {coll['points_count']} объектов")

    results.append("")
    results.append(f"Общее состояние: {overall_status}")
    results.append(f"Коллекция по умолчанию: {default_collection}")
    results.append(f"Embedding сервис: {embedding_service_url}")

    return "\n".join(results)
