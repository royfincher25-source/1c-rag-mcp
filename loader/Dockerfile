FROM python:3.11-slim

# Установка системных зависимостей
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Создание рабочей директории
WORKDIR /app

# Копирование common модуля (нужен для loader/config.py)
COPY common/ /app/common/

# Копирование requirements.txt и установка зависимостей
COPY loader/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копирование исходного кода loader
COPY loader/ .

# Экспонирование порта Streamlit
EXPOSE 8501

# Команда запуска
CMD ["streamlit", "run", "loader.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.maxUploadSize=1000"]
