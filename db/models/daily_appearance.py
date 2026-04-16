"""
Append-only log of which papers appeared in each daily/weekly/monthly HF list.
One row per (date_ref, paper_id) — never updated, only inserted.
This allows reconstructing historical upvote counts per crawl day.
"""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class DailyPaperAppearance(Base):
    __tablename__ = "daily_paper_appearances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    paper_id: Mapped[str] = mapped_column(String(64), nullable=False)
    date_ref: Mapped[str] = mapped_column(String(32), nullable=False)   # "2026-04-16" / "2026-W16" / "2026-04"
    granularity: Mapped[str] = mapped_column(String(16), nullable=False)  # daily/weekly/monthly
    upvotes_snapshot: Mapped[int] = mapped_column(Integer, default=0)    # upvotes at crawl time
    crawled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    __table_args__ = (
        UniqueConstraint("paper_id", "date_ref", "granularity", name="uq_daily_appearance"),
        # Append-only: never update this row after insert
    )
