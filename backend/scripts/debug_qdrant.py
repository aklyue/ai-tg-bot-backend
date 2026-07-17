"""Debug Qdrant collection - uses environment variables for configuration."""
import os
from qdrant_client import QdrantClient
from bot.config import QDRANT_URL, QDRANT_API_KEY, QDRANT_COLLECTION_NAME
import json

URL = QDRANT_URL
COLLECTION = QDRANT_COLLECTION_NAME
API_KEY = QDRANT_API_KEY

if not URL or not API_KEY:
    raise ValueError("QDRANT_URL and QDRANT_API_KEY must be set in .env file")

client = QdrantClient(
    url=URL,
    api_key=API_KEY
)


offset = None

while True:
    records, offset = client.scroll(
        collection_name=COLLECTION,
        limit=100,
        offset=offset,
        with_payload=True,
        with_vectors=False,
    )

    for rec in records:
        payload = rec.payload

        source = payload.get("metadata", {}).get("source", "")

        if "1eoDdo42FXrV6unkQhlmaOMQFupOpdnRFjM7_oZDP9XU" in source:
            print("=" * 80)
            print("НАШЕЛ ДОКУМЕНТ")
            print(payload)
            print("=" * 80)

    if offset is None:
        break