"""
pgvector client — wraps LangChain PGVector store.
"""

from langchain_community.vectorstores import PGVector

from core.config import get_settings
from rag.embedder import get_embedder

_store: PGVector | None = None

COLLECTION_NAME = "hf_paper_chunks"


def get_store() -> PGVector:
    global _store
    if _store is None:
        settings = get_settings()
        _store = PGVector(
            collection_name=COLLECTION_NAME,
            connection_string=settings.database_url.replace("+asyncpg", ""),
            embedding_function=get_embedder(),
        )
    return _store
