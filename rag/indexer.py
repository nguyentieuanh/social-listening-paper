import hashlib

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from core.schemas import PaperSignal
from db.repositories.index_status_repo import IndexStatusRepository
from rag.chunker import chunk_paper
from rag.store import get_store

logger = structlog.get_logger()


def _content_hash(paper: PaperSignal) -> str:
    content = f"{paper.title}{paper.abstract}{paper.upvotes}"
    return hashlib.sha256(content.encode()).hexdigest()[:64]


async def index_paper(paper: PaperSignal, session: AsyncSession) -> None:
    """Index a paper into pgvector if its content has changed."""
    repo = IndexStatusRepository(session)
    current_hash = _content_hash(paper)

    if not await repo.is_stale(paper.paper_id, current_hash):
        logger.debug("indexer.skip_unchanged", paper_id=paper.paper_id)
        return

    chunks = chunk_paper(paper)
    store = get_store()

    texts = [c.content for c in chunks]
    metadatas = [c.metadata for c in chunks]
    ids = [c.chunk_id for c in chunks]

    store.add_texts(texts=texts, metadatas=metadatas, ids=ids)

    chunk_ids = [c.chunk_id for c in chunks]
    await repo.upsert(paper.paper_id, current_hash, chunk_ids)
    logger.info("indexer.indexed", paper_id=paper.paper_id, chunks=len(chunks))
