"""
Скрипт для поиска через MCP инструменты
"""

import requests

# Настройки
MCP_URL = "http://localhost:8001/mcp"
COLLECTION = "1c_doc"

# Заголовки
headers = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
    "x-collection-name": COLLECTION
}

# Инициализация сессии
print("🔌 Инициализация сессии MCP...")
init_response = requests.post(
    MCP_URL,
    json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
    headers=headers
)
print(f"Ответ: {init_response.text}")

if init_response.status_code != 200:
    print(f"❌ Ошибка инициализации: {init_response.status_code}")
    exit(1)

session_id = init_response.headers.get("mcp-session-id")
if not session_id:
    print("❌ Не получен session ID")
    exit(1)

print(f"✅ Session ID: {session_id}\n")

# Добавляем session ID в заголовки
headers["mcp-session-id"] = session_id

# Поиск
query = "Последовательность событий при записи элемента справочника из формы элемента"
print(f"🔍 Поиск: {query}\n")

search_response = requests.post(
    MCP_URL,
    json={
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "search_pdf_docs",
            "arguments": {
                "query": query,
                "limit": 5
            }
        }
    },
    headers=headers
)

print(f"Статус: {search_response.status_code}")
print(f"Ответ: {search_response.text}")
