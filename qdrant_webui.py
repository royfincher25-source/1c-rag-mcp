"""
Qdrant Web UI - Простой интерфейс для просмотра данных в Qdrant

Запуск:
    streamlit run qdrant_webui.py

Или открыть: http://localhost:8502
"""

import logging
import threading
import streamlit as st
import requests
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
import json

# Настройка логирования
logger = logging.getLogger(__name__)


# Конфигурация страницы
st.set_page_config(
    page_title="Qdrant Web UI",
    page_icon="🔍",
    layout="wide"
)

# Боковая панель
with st.sidebar:
    st.title("⚙️ Настройки")

    qdrant_host = st.text_input("Хост Qdrant", value="localhost")
    qdrant_port = st.number_input("Порт Qdrant", value=6333, min_value=1, max_value=65535)

    st.divider()

    if st.button("🔄 Подключиться", type="primary"):
        st.session_state.connected = False
        try:
            client = QdrantClient(host=qdrant_host, port=qdrant_port)
            collections = client.get_collections()
            st.session_state.connected = True
            st.session_state.client = client
            st.session_state.collections = collections.collections
            st.session_state.qdrant_host = qdrant_host
            st.session_state.qdrant_port = qdrant_port
            st.success("✅ Подключено!")
        except Exception as e:
            st.error(f"❌ Ошибка подключения: {e}")
            st.session_state.connected = False

    st.divider()

    if st.session_state.get("connected", False):
        st.success("✅ Подключено к Qdrant")
        st.info(f"📦 Коллекций: {len(st.session_state.collections)}")


def delete_collection_with_feedback(client, collection_name: str) -> tuple[bool, str]:
    """
    Удаление коллекции с возвратом статуса и сообщения
    
    Args:
        client: QdrantClient
        collection_name: Имя коллекции
        
    Returns:
        (success: bool, message: str)
    """
    try:
        client.delete_collection(collection_name)
        logger.info(f"Коллекция '{collection_name}' успешно удалена")
        return True, f"✅ Коллекция '{collection_name}' удалена"
    except Exception as e:
        error_msg = f"❌ Ошибка удаления: {e}"
        logger.error(error_msg)
        return False, error_msg


# Заголовок
st.title("🔍 Qdrant Web UI")
st.markdown("**Просмотр данных в векторной базе Qdrant**")

# Проверка подключения
if not st.session_state.get("connected", False):
    st.warning("⚠️ Подключитесь к Qdrant через боковую панель")
    st.stop()

# Получаем клиент из сессии
client = st.session_state.client
collections = st.session_state.collections

# Вкладки
tab1, tab2, tab3 = st.tabs(["📦 Коллекции", "📄 Записи", "🔍 Поиск"])

# Вкладка 1: Список коллекций
with tab1:
    st.header("📦 Коллекции")
    
    if not collections:
        st.info("Коллекции не найдены")
    else:
        for coll in collections:
            with st.expander(f"📦 {coll.name}", expanded=False):
                # Получаем детальную информацию
                try:
                    coll_info = client.get_collection(coll.name)
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Объектов", f"{coll_info.points_count:,}")
                    with col2:
                        st.metric("Статус", coll_info.status)
                    with col3:
                        st.metric("Сегментов", coll_info.segments_count)
                    
                    # Информация о векторах
                    st.subheader("Векторы")
                    vectors_config = coll_info.config.params.vectors
                    if isinstance(vectors_config, dict):
                        for vec_name, vec_config in vectors_config.items():
                            st.json({
                                "name": vec_name,
                                "size": vec_config.size,
                                "distance": str(vec_config.distance),
                                "on_disk": vec_config.on_disk
                            })
                    else:
                        st.json({
                            "size": vectors_config.size,
                            "distance": str(vectors_config.distance)
                        })
                    
                    # Кнопка удаления
                    st.divider()
                    col_del1, col_del2 = st.columns([4, 1])
                    with col_del1:
                        st.warning("⚠️ Удаление коллекции необратимо!")
                    with col_del2:
                        if st.button("🗑️ Удалить", key=f"del_{coll.name}", type="secondary"):
                            with st.spinner(f"Удаление коллекции '{coll.name}'..."):
                                success, message = delete_collection_with_feedback(client, coll.name)
                            
                            if success:
                                st.success(message)
                                # Очищаем сессию и перезагружаем
                                if "connected" in st.session_state:
                                    st.session_state.connected = False
                                if "selected_collection" in st.session_state:
                                    del st.session_state.selected_collection
                                st.rerun()
                            else:
                                st.error(message)
                    
                    # Сохраняем имя коллекции в сессии
                    st.session_state.selected_collection = coll.name
                    
                except Exception as e:
                    st.error(f"Ошибка получения информации: {e}")

# Вкладка 2: Просмотр записей
with tab2:
    st.header("📄 Просмотр записей")

    # Выбор коллекции
    collection_names = [c.name for c in collections]
    
    if not collection_names:
        st.info("Нет доступных коллекций. Загрузите данные через Loader (http://localhost:8501)")
        st.stop()
    
    selected_collection = st.selectbox(
        "Выберите коллекцию",
        collection_names,
        index=0 if st.session_state.get("selected_collection") is None else collection_names.index(st.session_state.get("selected_collection", collection_names[0]))
    )
    
    col1, col2 = st.columns([3, 1])
    with col1:
        limit = st.slider("Количество записей", 1, 100, 10)
    with col2:
        show_vectors = st.checkbox("Показать векторы", value=False)
    
    if st.button("📥 Загрузить записи", type="primary"):
        try:
            records, next_offset = client.scroll(
                collection_name=selected_collection,
                limit=limit,
                with_payload=True,
                with_vectors=show_vectors
            )
            
            if not records:
                st.info("Записей не найдено")
            else:
                st.success(f"Найдено записей: {len(records)}")
                
                for i, record in enumerate(records, 1):
                    with st.expander(f"📌 Запись #{i} (ID: {str(record.id)[:8]}...)", expanded=False):
                        if record.score:
                            st.metric("Релевантность", f"{record.score:.3f}")
                        
                        payload = record.payload or {}
                        
                        # Показываем метаданные
                        st.subheader("Метаданные")
                        st.json(payload)
                        
                        # Показываем векторы если включено
                        if show_vectors and record.vector:
                            st.subheader("Векторы")
                            if isinstance(record.vector, dict):
                                for vec_name, vec_data in record.vector.items():
                                    st.write(f"**{vec_name}** (первые 10 значений): {vec_data[:10]}")
                            else:
                                st.write(f"**Вектор** (первые 10 значений): {record.vector[:10]}")
                
        except Exception as e:
            st.error(f"Ошибка загрузки: {e}")

# Вкладка 3: Поиск
with tab3:
    st.header("🔍 Поиск")

    # Выбор коллекции
    collection_names = [c.name for c in collections]
    
    if not collection_names:
        st.info("Нет доступных коллекций. Загрузите данные через Loader (http://localhost:8501)")
        st.stop()
    
    selected_collection = st.selectbox(
        "Выберите коллекцию для поиска",
        collection_names,
        key="search_collection"
    )
    
    query_text = st.text_area("Поисковый запрос", height=100, placeholder="Введите текст для поиска...")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        limit = st.number_input("Лимит результатов", min_value=1, max_value=100, value=5)
    with col2:
        use_multivector = st.checkbox("Мультивектор", value=True)
    with col3:
        search_button = st.button("🔍 Найти", type="primary", use_container_width=True)
    
    if search_button and query_text:
        try:
            st.info("⚠️ Для поиска требуется эмбеддинг запроса. Используйте MCP инструменты для полноценного поиска.")
            
            # Показываем пример как искать через MCP
            st.code(f"""
# В Qwen Code или другом MCP клиенте:
search_1c_documentation(query="{query_text}", limit={limit})
search_pdf_docs(query="{query_text}", limit={limit})
            """, language="python")
            
        except Exception as e:
            st.error(f"Ошибка поиска: {e}")

# Футер
st.divider()
st.caption("Qdrant Web UI v1.0 | Для полноценного поиска используйте MCP инструменты")
