# Common configuration module for 1C RAG MCP
# Shared configuration settings for mcp, loader, and embeddings services

import logging
import os

from dotenv import load_dotenv

load_dotenv()

# Logging configuration
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Qdrant settings
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "1c_rag")

# Embedding service settings
EMBEDDING_SERVICE_URL = os.getenv("EMBEDDING_SERVICE_URL", "http://localhost:5000")

# Server settings
SERVER_NAME = os.getenv("SERVER_NAME", "1C RAG MCP")
SERVER_HOST = os.getenv("SERVER_HOST", "0.0.0.0")
SERVER_PORT = int(os.getenv("SERVER_PORT", "8001"))

# RAG settings
DEFAULT_SEARCH_LIMIT = int(os.getenv("DEFAULT_SEARCH_LIMIT", "5"))
MAX_SEARCH_LIMIT = int(os.getenv("MAX_SEARCH_LIMIT", "10"))
MIN_SEARCH_LIMIT = int(os.getenv("MIN_SEARCH_LIMIT", "1"))

# Request timeout settings
EMBEDDING_REQUEST_TIMEOUT = int(os.getenv("EMBEDDING_REQUEST_TIMEOUT", "10"))
HEALTH_CHECK_TIMEOUT = int(os.getenv("HEALTH_CHECK_TIMEOUT", "5"))

# Transport settings
TRANSPORT_TYPE = os.getenv("TRANSPORT_TYPE", "streamable-http")

# Multivector search settings
OBJECT_NAME_VECTOR = "object_name"
FRIENDLY_NAME_VECTOR = "friendly_name"
PREFETCH_LIMIT_MULTIPLIER = int(os.getenv("PREFETCH_LIMIT_MULTIPLIER", "3"))

# Loader settings
ROW_BATCH_SIZE = int(os.getenv("ROW_BATCH_SIZE", "100"))
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "10"))


def get_config_summary() -> dict:
    """Get summary of current configuration (without sensitive data)"""
    return {
        "qdrant": {
            "host": QDRANT_HOST,
            "port": QDRANT_PORT,
            "collection": COLLECTION_NAME,
        },
        "embedding_service": {"url": EMBEDDING_SERVICE_URL},
        "server": {"name": SERVER_NAME, "host": SERVER_HOST, "port": SERVER_PORT},
        "rag": {
            "default_limit": DEFAULT_SEARCH_LIMIT,
            "max_limit": MAX_SEARCH_LIMIT,
            "min_limit": MIN_SEARCH_LIMIT,
        },
        "timeouts": {
            "embedding_request": EMBEDDING_REQUEST_TIMEOUT,
            "health_check": HEALTH_CHECK_TIMEOUT,
        },
        "transport": TRANSPORT_TYPE,
    }
