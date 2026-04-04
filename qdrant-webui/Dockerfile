FROM python:3.11-slim

WORKDIR /app

# Установка зависимостей
RUN pip install --no-cache-dir \
    streamlit \
    qdrant-client \
    requests

# Копирование приложения
COPY qdrant_webui.py .

# Порт
EXPOSE 8502

# Запуск
CMD ["streamlit", "run", "qdrant_webui.py", "--server.port=8502", "--server.address=0.0.0.0"]
