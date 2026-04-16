from dataclasses import dataclass, field

from core.schemas import PaperSignal


@dataclass
class Chunk:
    chunk_id: str
    content: str
    metadata: dict = field(default_factory=dict)
    score: float = 0.0


def chunk_paper(paper: PaperSignal) -> list[Chunk]:
    """
    Each paper → 2 chunks:
    1. Title + Abstract (semantic search)
    2. Topics + Keywords (BM25 exact keyword match)
    Metadata includes novelty_score and upvote_score for reranking.
    """
    return [
        Chunk(
            chunk_id=f"{paper.paper_id}_abstract",
            content=f"{paper.title}\n\n{paper.abstract[:800]}",
            metadata={
                "paper_id": paper.paper_id,
                "published_at": str(paper.published_at),
                "novelty_score": paper.novelty_score,
                "upvote_score": paper.upvote_score,
                "lifecycle": paper.lifecycle_phase,
                "topics": paper.topics,
            },
        ),
        Chunk(
            chunk_id=f"{paper.paper_id}_topics",
            content=" ".join(paper.topics + paper.keywords),
            metadata={"paper_id": paper.paper_id},
        ),
    ]
