from datetime import date

from sqlalchemy import select, func

from db.models.paper import PaperRecord
from db.repositories.base import BaseRepository

# Fields that are set once at insert and never overwritten.
# content_hash is based on title+abstract — if these genuinely change (very rare),
# we still preserve published_at and authors from the original fetch.
_IMMUTABLE_FIELDS = {"paper_id", "title", "authors", "abstract_raw", "published_at", "content_hash"}

# Fields that are updated on every crawl — these reflect the current live state.
_MUTABLE_FIELDS = {"upvotes", "upvote_score", "fetched_at"}

# Fields updated by the scorer pipeline after topic labeling.
_SCORER_FIELDS = {"abstract_sanitized", "novelty_score", "lifecycle_phase"}


class PaperRepository(BaseRepository[PaperRecord]):
    model = PaperRecord

    async def upsert(self, paper_id: str, data: dict) -> tuple[PaperRecord, bool]:
        """
        Insert or update a paper record.

        Insert rule: all fields set from `data`.
        Update rule:
          - Immutable fields (title, abstract_raw, authors, published_at, content_hash)
            are ONLY updated if the content_hash changed — meaning the paper content
            genuinely changed on HF (very rare).
          - Mutable fields (upvotes, upvote_score, fetched_at) are ALWAYS updated
            to reflect the latest crawled state.
          - content_hash is hash(title + abstract) — does NOT include upvotes,
            so daily upvote changes do not trigger immutable field rewrites.

        Returns (record, created=True if new insert / False if existing).
        """
        stmt = select(PaperRecord).where(PaperRecord.paper_id == paper_id)
        existing = (await self.session.execute(stmt)).scalar_one_or_none()

        if existing:
            # Always update mutable (live) fields
            for field in _MUTABLE_FIELDS:
                if field in data:
                    setattr(existing, field, data[field])

            # Only update immutable fields if content genuinely changed
            new_hash = data.get("content_hash")
            if new_hash and existing.content_hash != new_hash:
                for field in _IMMUTABLE_FIELDS - {"paper_id"}:
                    if field in data:
                        setattr(existing, field, data[field])

            # Scorer fields — updated by scorer pipeline, not by raw fetch
            for field in _SCORER_FIELDS:
                if field in data:
                    setattr(existing, field, data[field])

            return existing, False

        record = PaperRecord(paper_id=paper_id, **data)
        return await self.add(record), True

    async def get_high_novelty(
        self, threshold: float = 0.7, limit: int = 20
    ) -> list[PaperRecord]:
        """
        Surface papers with unusual topic combinations.
        Paper Espresso Section 4.4: novelty → 2× upvotes.
        """
        stmt = (
            select(PaperRecord)
            .where(PaperRecord.novelty_score >= threshold)
            .order_by(PaperRecord.novelty_score.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_by_paper_id(self, paper_id: str) -> PaperRecord | None:
        stmt = select(PaperRecord).where(PaperRecord.paper_id == paper_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def update_scores(
        self,
        paper_id: str,
        novelty_score: float,
        upvote_score: float,
        lifecycle_phase: str | None,
        abstract_sanitized: str,
    ) -> None:
        """Write scorer results back to DB. Only called for HF papers (not GitHub repos)."""
        stmt = select(PaperRecord).where(PaperRecord.paper_id == paper_id)
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing:
            existing.novelty_score = novelty_score
            existing.upvote_score = upvote_score
            existing.lifecycle_phase = lifecycle_phase
            existing.abstract_sanitized = abstract_sanitized

    async def search(
        self,
        keyword: str,
        date_from: date | None = None,
        date_to: date | None = None,
        min_upvotes: int = 0,
        sort_by: str = "upvotes",
        limit: int = 20,
    ) -> tuple[list[PaperRecord], int]:
        """
        Full-text search across title + abstract_sanitized.
        Returns (results, total_count_before_limit).
        """
        pattern = f"%{keyword.lower()}%"
        base = (
            select(PaperRecord)
            .where(
                func.lower(PaperRecord.title + " " + func.coalesce(PaperRecord.abstract_sanitized, "")).like(pattern)
            )
            .where(PaperRecord.upvotes >= min_upvotes)
        )
        if date_from:
            base = base.where(PaperRecord.published_at >= date_from)
        if date_to:
            base = base.where(PaperRecord.published_at <= date_to)

        # Total count
        count_stmt = select(func.count()).select_from(base.subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        # Sorted results
        order_col = {
            "upvotes": PaperRecord.upvotes.desc(),
            "novelty_score": PaperRecord.novelty_score.desc(),
            "published_at": PaperRecord.published_at.desc(),
        }.get(sort_by, PaperRecord.upvotes.desc())

        stmt = base.order_by(order_col).limit(limit)
        records = list((await self.session.execute(stmt)).scalars().all())
        return records, total

    async def get_by_date(
        self, published_at: str, limit: int = 100
    ) -> list[PaperRecord]:
        """Fetch papers published on a specific date (ISO string)."""
        from datetime import date

        stmt = (
            select(PaperRecord)
            .where(PaperRecord.published_at == date.fromisoformat(published_at))
            .order_by(PaperRecord.upvotes.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())
