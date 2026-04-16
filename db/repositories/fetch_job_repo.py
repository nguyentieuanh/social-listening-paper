from datetime import datetime, timezone

from db.models.fetch_job import FetchJob
from db.repositories.base import BaseRepository


class FetchJobRepository(BaseRepository[FetchJob]):
    model = FetchJob

    async def create_running(self, granularity: str, date_ref: str) -> FetchJob:
        job = FetchJob(
            granularity=granularity,
            date_ref=date_ref,
            status="RUNNING",
            started_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        return await self.add(job)

    async def mark_completed(self, job: FetchJob, paper_count: int) -> FetchJob:
        job.status = "COMPLETED"
        job.paper_count = paper_count
        job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        return job

    async def mark_failed(self, job: FetchJob, error: str) -> FetchJob:
        job.status = "FAILED"
        job.error_message = error
        job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        return job
