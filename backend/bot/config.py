import os
from dotenv import load_dotenv

load_dotenv()

TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN")
TELEGRAM_PROXY = os.getenv("TELEGRAM_PROXY") or os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY")
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
WEB_SERVER_PORT = int(os.getenv("WEB_SERVER_PORT", "8080"))
STREAM_UPDATE_INTERVAL = int(os.getenv("STREAM_UPDATE_INTERVAL", "200"))
MAX_HISTORY_LENGTH = int(os.getenv("MAX_HISTORY_LENGTH", "20"))
MAX_PROXY_RETRIES = int(os.getenv("MAX_PROXY_RETRIES", "3"))

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://bothub.chat/api/v2/openai/v1")
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
OPENAI_LLM_MODEL = os.getenv("OPENAI_LLM_MODEL", "gpt-4o-mini")
OPENAI_LLM_TEMPERATURE = float(os.getenv("OPENAI_LLM_TEMPERATURE", "0.1"))

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_COLLECTION_NAME = os.getenv("QDRANT_COLLECTION_NAME", "knowledge_base")
QDRANT_VECTOR_SIZE = int(os.getenv("QDRANT_VECTOR_SIZE", "1536"))
QDRANT_RETRIES = int(os.getenv("QDRANT_RETRIES", "20"))
QDRANT_RETRY_DELAY = float(os.getenv("QDRANT_RETRY_DELAY", "1.0"))
MIN_RELEVANCE_SCORE = float(os.getenv("MIN_RELEVANCE_SCORE", "0.15"))

SONIOX_API_KEY = os.getenv("SONIOX_API_KEY")
SONIOX_API_BASE_URL = os.getenv("SONIOX_API_BASE_URL", "https://api.soniox.com")
SONIOX_MODEL = os.getenv("SONIOX_MODEL", "stt-async-v5")
SONIOX_LANGUAGE_HINTS = os.getenv("SONIOX_LANGUAGE_HINTS", "ru").split(",")

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))
SEARCH_K = int(os.getenv("SEARCH_K", "20"))
SEARCH_FETCH_K = int(os.getenv("SEARCH_FETCH_K", "100"))
FALLBACK_SEARCH_K = int(os.getenv("FALLBACK_SEARCH_K", "5"))
FALLBACK_SEARCH_FETCH_K = int(os.getenv("FALLBACK_SEARCH_FETCH_K", "20"))

SOURCES_META = {
    "https://best.baza.bz": {"name": "ЖК Бестселлер (Москва)", "type": "website"},
    "https://alisa.baza.bz": {"name": "ЖК Алиса (Екатеринбург)", "type": "website"},
    "https://docs.google.com/document/d/1eoDdo42FXrV6unkQhlmaOMQFupOpdnRFjM7_oZDP9XU/edit": {"name": "ЖК Бестселлер — Инструменты продаж", "type": "document"},
    "https://docs.google.com/spreadsheets/d/1p1DZQPIQC4cc2V4K3Z3M4RaIrU6L9NjVd2tbvJXXPls/edit": {"name": "ЖК Алиса — База знаний", "type": "document"},
    "https://docs.google.com/document/d/16m4dXLBi8sSEiquaUvO2tZycpiFVOUfsXl-QdIsKDpE/edit": {"name": "Инструменты продаж 2 волны (Алиса/ДМД)", "type": "document"},
    "https://cloud.baza.bz/index.php/apps/files/files/2351865?dir=/ЖК/Бестселлер/умный%20дом&editing=false&openfile=true": {"name": "ЖК Бестселлер — умная квартира и умный дом", "type": "document"},
    "https://cloud.baza.bz/index.php/apps/files/files/2508899?dir=/ЖК/Бестселлер/презентации/финальная%20презентация": {"name": "ЖК Бестселлер — общая презентация проекта", "type": "document"},
    "https://disk.yandex.ru/d/BXqSX-BtE_IT2g": {"name": "Все презентации проектов", "type": "document"},
}

KNOWLEDGE_SOURCES = {
    "websites": [
        "https://best.baza.bz",
        "https://alisa.baza.bz",
    ],
    "documents": [
        "https://docs.google.com/document/d/1eoDdo42FXrV6unkQhlmaOMQFupOpdnRFjM7_oZDP9XU/edit",
        "https://docs.google.com/spreadsheets/d/1p1DZQPIQC4cc2V4K3Z3M4RaIrU6L9NjVd2tbvJXXPls/edit",
        "https://docs.google.com/document/d/16m4dXLBi8sSEiquaUvO2tZycpiFVOUfsXl-QdIsKDpE/edit",
        "https://cloud.baza.bz/index.php/apps/files/files/2351865?dir=/ЖК/Бестселлер/умный%20дом&editing=false&openfile=true",
        "https://cloud.baza.bz/index.php/apps/files/files/2508899?dir=/ЖК/Бестселлер/презентации/финальная%20презентация",
        "https://disk.yandex.ru/d/BXqSX-BtE_IT2g",
    ]
}

def validate_config():
    """Validate that all required environment variables are set."""
    required_vars = ["TG_BOT_TOKEN", "OPENAI_API_KEY", "SONIOX_API_KEY"]
    missing = [var for var in required_vars if not os.getenv(var)]
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")