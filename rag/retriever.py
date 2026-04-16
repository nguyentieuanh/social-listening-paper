"""
Hybrid BM25 + dense retrieval with Jaccard reranking.
"""

import structlog
from rank_bm25 import BM25Okapi

from rag.chunker import Chunk
from rag.embedder import get_embedder
from rag.store import get_store

logger = structlog.get_logger()


def _tokenize(text: str) -> list[str]:
    return text.lower().split()


def _build_bm25(chunks: list[Chunk]) -> BM25Okapi:
    tokenized = [_tokenize(c.content) for c in chunks]
    return BM25Okapi(tokenized)


def _merge_and_dedup(dense: list[Chunk], sparse: list[Chunk]) -> list[Chunk]:
    seen: set[str] = set()
    merged = []
    for chunk in dense + sparse:
        if chunk.chunk_id not in seen:
            seen.add(chunk.chunk_id)
            merged.append(chunk)
    return merged


def _extract_query_topics(query: str) -> list[str]:
    """Simple heuristic — real impl would use the topic labeler."""
    words = query.split()
    return [" ".join(words[i : i + 2]) for i in range(len(words) - 1)] + words


def _mean_jaccard(query_topics: list[str], paper_topics: list[str]) -> float:
    if not query_topics or not paper_topics:
        return 0.0
    q_set = set(t.lower() for t in query_topics)
    p_set = set(t.lower() for t in paper_topics)
    intersection = len(q_set & p_set)
    union = len(q_set | p_set)
    return intersection / union if union > 0 else 0.0


def rerank_with_jaccard(query: str, candidates: list[Chunk], top_k: int) -> list[Chunk]:
    """
    Boost score if paper topics have high Jaccard with query topics.
    Prioritizes "unexpected intersections" (Paper Espresso Section 4.5, takeaway 3).
    """
    query_topics = _extract_query_topics(query)
    for chunk in candidates:
        paper_topics = chunk.metadata.get("topics", [])
        j_boost = _mean_jaccard(query_topics, paper_topics) * 0.3
        n_boost = chunk.metadata.get("novelty_score", 0) * 0.1
        chunk.score = chunk.score * (1 + j_boost + n_boost)
    return sorted(candidates, key=lambda c: c.score, reverse=True)[:top_k]


async def retrieve(
    query: str,
    top_k: int,
    filters: dict,
    trace_id: str,
    all_chunks: list[Chunk] | None = None,
) -> list[Chunk]:
    """
    3-stage retrieval:
    1. Dense: LangChain VectorStore similarity
    2. Sparse: BM25 (keyword exact match — important for "GRPO", "LoRA", "DiT")
    3. Rerank: merge + Jaccard boost for "unexpected intersections"
    """
    store = get_store()
    embedder = get_embedder()

    # 1. Dense retrieval
    query_emb = await embedder.aembed_query(query)
    raw_dense = store.similarity_search_by_vector(query_emb, k=top_k * 3, filter=filters)
    dense_chunks = [
        Chunk(
            chunk_id=doc.metadata.get("chunk_id", doc.id or ""),
            content=doc.page_content,
            metadata=doc.metadata,
            score=1.0,
        )
        for doc in raw_dense
    ]

    # 2. Sparse BM25 (if corpus chunks provided)
    sparse_chunks: list[Chunk] = []
    if all_chunks:
        bm25 = _build_bm25(all_chunks)
        scores = bm25.get_scores(_tokenize(query))
        scored = sorted(zip(scores, all_chunks), key=lambda x: x[0], reverse=True)
        sparse_chunks = [
            Chunk(
                chunk_id=c.chunk_id,
                content=c.content,
                metadata=c.metadata,
                score=float(s),
            )
            for s, c in scored[: top_k * 3]
        ]

    candidates = _merge_and_dedup(dense_chunks, sparse_chunks)
    logger.info(
        "retriever.candidates", query=query[:80], count=len(candidates), trace_id=trace_id
    )
    return rerank_with_jaccard(query, candidates, top_k)
