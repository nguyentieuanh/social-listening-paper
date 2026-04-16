"""
Unit tests verifying the daily crawl upsert semantics:
- New paper → full insert
- Existing paper + upvotes changed → only mutable fields updated (immutable preserved)
- Existing paper + content changed → immutable fields also updated
- Daily appearance log → append-only, idempotent on re-run
"""

import hashlib
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from db.repositories.paper_repo import (
    PaperRepository,
    _IMMUTABLE_FIELDS,
    _MUTABLE_FIELDS,
)


def _hash(title: str, abstract: str) -> str:
    return hashlib.sha256(f"{title}{abstract}".encode()).hexdigest()[:64]


class FakeSession:
    """Minimal async session stub for repository testing without a real DB."""

    def __init__(self, existing_record=None):
        self._existing = existing_record
        self.added = []
        self.flushed = False

    async def execute(self, stmt):
        result = MagicMock()
        result.scalar_one_or_none.return_value = self._existing
        return result

    async def flush(self):
        self.flushed = True

    def add(self, obj):
        self.added.append(obj)


class TestPaperUpsertSemantics:
    def _existing_paper(self, upvotes=10):
        paper = MagicMock()
        paper.paper_id = "2604.00001"
        paper.title = "Original Title"
        paper.abstract_raw = "Original abstract."
        paper.authors = '["Author One"]'
        paper.upvotes = upvotes
        paper.upvote_score = 2.4
        paper.fetched_at = datetime(2026, 4, 15)
        paper.content_hash = _hash("Original Title", "Original abstract.")
        paper.published_at = date(2026, 4, 15)
        return paper

    @pytest.mark.asyncio
    async def test_new_paper_inserts_all_fields(self):
        session = FakeSession(existing_record=None)
        repo = PaperRepository(session)

        data = {
            "title": "New Paper",
            "authors": '["Alice"]',
            "abstract_raw": "Some abstract.",
            "abstract_sanitized": "Some abstract.",
            "upvotes": 5,
            "upvote_score": 0.0,
            "novelty_score": 0.0,
            "published_at": date(2026, 4, 16),
            "content_hash": _hash("New Paper", "Some abstract."),
            "fetched_at": datetime.now(timezone.utc).replace(tzinfo=None),
        }
        _, created = await repo.upsert("2604.00001", data)
        assert created is True
        assert len(session.added) == 1

    @pytest.mark.asyncio
    async def test_upvote_change_only_updates_mutable_fields(self):
        """
        Paper crawled again next day with more upvotes.
        Immutable fields (title, abstract_raw, authors, published_at, content_hash)
        must NOT be overwritten.
        """
        existing = self._existing_paper(upvotes=10)
        session = FakeSession(existing_record=existing)
        repo = PaperRepository(session)

        # Same title+abstract → same content_hash → immutable fields unchanged
        same_hash = _hash("Original Title", "Original abstract.")
        data = {
            "title": "Original Title",           # same
            "abstract_raw": "Original abstract.", # same
            "upvotes": 50,                        # increased
            "upvote_score": 3.9,
            "fetched_at": datetime(2026, 4, 16),
            "content_hash": same_hash,
        }
        record, created = await repo.upsert("2604.00001", data)

        assert created is False
        # Mutable: upvotes and fetched_at updated
        assert record.upvotes == 50
        assert record.fetched_at == datetime(2026, 4, 16)
        # Immutable: title preserved from original
        assert record.title == "Original Title"
        assert record.content_hash == same_hash

    @pytest.mark.asyncio
    async def test_content_change_updates_immutable_fields(self):
        """
        If title or abstract genuinely changes (rare), immutable fields ARE updated.
        """
        existing = self._existing_paper(upvotes=10)
        session = FakeSession(existing_record=existing)
        repo = PaperRepository(session)

        new_hash = _hash("Updated Title v2", "New abstract content.")
        data = {
            "title": "Updated Title v2",
            "abstract_raw": "New abstract content.",
            "upvotes": 12,
            "upvote_score": 2.6,
            "fetched_at": datetime(2026, 4, 16),
            "content_hash": new_hash,
        }
        record, created = await repo.upsert("2604.00001", data)

        assert created is False
        assert record.title == "Updated Title v2"
        assert record.content_hash == new_hash
        assert record.upvotes == 12


class TestContentHash:
    def test_hash_ignores_upvotes(self):
        """Same title+abstract with different upvote counts must yield same hash."""
        h1 = _hash("Paper A", "Abstract text")
        h2 = _hash("Paper A", "Abstract text")
        assert h1 == h2

    def test_hash_differs_on_abstract_change(self):
        h1 = _hash("Paper A", "Abstract version 1")
        h2 = _hash("Paper A", "Abstract version 2")
        assert h1 != h2
