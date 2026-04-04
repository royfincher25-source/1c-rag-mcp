# Конфигурация для MCP сервера 1С RAG
# Реэкспортирует настройки из общего модуля common.config

import sys
from pathlib import Path

# Добавляем родительскую директорию в путь для импорта common
parent_dir = str(Path(__file__).parent.parent)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# Импортируем все настройки из общего модуля
from common.config import *  # noqa: F401, F403

# Специфичные для MCP настройки
import os

# Лимит для scroll операции (подсчёт типов объектов)
OBJECT_TYPE_SCROLL_LIMIT = int(os.getenv("OBJECT_TYPE_SCROLL_LIMIT", "1000"))
