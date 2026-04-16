"""
Unit tests for the DailyAppearanceRepository — append-only log.
"""

from datetime import datetime
from unittest.mock import MagicMock

import pytest

from db.repositories.daily_appearance_repo import DailyAppearanceRepository


class FakeSession:
    def __init__(self, existing=None):
        self._existing = existing
        self.added = []

    async def execute(self, stmt):
        result = MagicMock()
        result.scalar_one_or_none.return_value = self._existing
        return result

    async def flush(self):
        pass

    def add(self, obj):
        self.added.append(obj)


class TestDailyAppearanceRepository:
    @pytest.mark.asyncio
    async def test_inserts_new_appearance(self):
        session = FakeSession(existing=None)
        repo = DailyAppearanceRepository(session)

        record, created = await repo.insert_if_new(
            paper_id="2604.00001",
            date_ref="2026-04-16",
            granularity="daily",
            upvotes_snapshot=25,
        )
        assert created is True
        assert len(session.added) == 1
        assert session.added[0].upvotes_snapshot == 25

    @pytest.mark.asyncio
    async def test_idempotent_on_rerun(self):
        """
        If the same crawl runs twice in a day, the second run must NOT create a duplicate.
        """
        existing = MagicMock()
        existing.paper_id = "2604.00001"
        existing.date_ref = "2026-04-16"
        existing.granularity = "daily"
        existing.upvotes_snapshot = 25

        session = FakeSession(existing=existing)
        repo = DailyAppearanceRepository(session)

        record, created = await repo.insert_if_new(
            paper_id="2604.00001",
            date_ref="2026-04-16",
            granularity="daily",
            upvotes_snapshot=30,  # upvotes changed, but we do NOT update
        )
        assert created is False
        assert len(session.added) == 0
        # Existing record upvotes_snapshot stays at 25 — not overwritten
        assert record.upvotes_snapshot == 25

    @pytest.mark.asyncio
    async def test_different_dates_create_separate_rows(self):
        """
        Same paper, different date_ref → separate appearance records.
        """
        session = FakeSession(existing=None)  # no existing for this date
        repo = DailyAppearanceRepository(session)

        _, created = await repo.insert_if_new(
            paper_id="2604.00001",
            date_ref="2026-04-17",
            granularity="daily",
            upvotes_snapshot=40,
        )
        assert created is True
        assert len(session.added) == 1
