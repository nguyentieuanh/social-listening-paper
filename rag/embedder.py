from langchain_openai import OpenAIEmbeddings

from core.config import get_settings

_embedder = None


def get_embedder() -> OpenAIEmbeddings:
    global _embedder
    if _embedder is None:
        settings = get_settings()
        _embedder = OpenAIEmbeddings(model=settings.embedding_model)
    return _embedder
