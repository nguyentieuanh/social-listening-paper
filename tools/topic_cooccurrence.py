from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from db.repositories.cooccurrence_repo import CooccurrenceRepository
from db.repositories.topic_repo import TopicRepository
from tools.base import BaseTool


class CooccurrenceArgs(BaseModel):
    topics: list[str]   # query topics to look up co-occurrence for


class CooccurrenceResult(BaseModel):
    matrix: dict[str, dict[str, float]]   # topic → {co_topic: jaccard}
    topic_counts: dict[str, int]
    total_papers: int


class TopicCooccurrenceTool(BaseTool):
    name = "topic_cooccurrence"
    timeout_seconds = 10

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _execute(self, args: CooccurrenceArgs) -> CooccurrenceResult:
        cooc_repo = CooccurrenceRepository(self._session)
        topic_repo = TopicRepository(self._session)

        raw_matrix = await cooc_repo.get_matrix()
        all_topics = await topic_repo.list_all(limit=500)

        topic_counts = {t.label: t.paper_count for t in all_topics}
        total_papers = sum(topic_counts.values()) // max(1, len(topic_counts))  # rough estimate

        # Build nested dict for queried topics
        result_matrix: dict[str, dict[str, float]] = {}
        for topic in args.topics:
            result_matrix[topic] = {}

        for (t_a, t_b), raw_count in raw_matrix.items():
            for topic in args.topics:
                if topic in (t_a, t_b):
                    co_topic = t_b if topic == t_a else t_a
                    # Use jaccard — fetch from DB
                    result_matrix.setdefault(topic, {})[co_topic] = float(raw_count)

        return CooccurrenceResult(
            matrix=result_matrix,
            topic_counts=topic_counts,
            total_papers=total_papers,
        )
