# Конфигурация для loader
# Реэкспортирует настройки из общего модуля common.config с дополнениями

import sys
from pathlib import Path

# Добавляем родительскую директорию в путь для импорта common
parent_dir = str(Path(__file__).parent.parent)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# Импортируем все настройки из общего модуля
from common.config import *  # noqa: F401, F403

# Переопределяем специфичные для loader настройки
import os

# Параметры батчинга
# ОПТИМИЗИРОВАНО для быстрой загрузки больших объёмов (38 755+ чанков)
ROW_BATCH_SIZE = int(os.getenv("ROW_BATCH_SIZE", "500"))
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "128"))

# Максимальный размер батча эмбеддингов (ограничение сервиса)
MAX_EMBEDDING_BATCH_SIZE = 256

# Проверка на превышение максимального размера
if EMBEDDING_BATCH_SIZE > MAX_EMBEDDING_BATCH_SIZE:
    EMBEDDING_BATCH_SIZE = MAX_EMBEDDING_BATCH_SIZE
    print(f"⚠️  EMBEDDING_BATCH_SIZE уменьшен до {MAX_EMBEDDING_BATCH_SIZE}")
