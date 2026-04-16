from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class PaperRecord(Base):
    __tablename__ = "papers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    paper_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(Text)
    authors: Mapped[str] = mapped_column(Text)           # JSON array string
    abstract_raw: Mapped[str] = mapped_column(Text)
    abstract_sanitized: Mapped[str] = mapped_column(Text)  # used in RAG
    upvotes: Mapped[int] = mapped_column(Integer, default=0)
    upvote_score: Mapped[float] = mapped_column(Float, default=0.0)
    novelty_score: Mapped[float] = mapped_column(Float, default=0.0)
    lifecycle_phase: Mapped[str | None] = mapped_column(String(64), nullable=True)
    published_at: Mapped[date] = mapped_column(Date, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64))
    fetched_at: Mapped[datetime] = mapped_column(DateTime)

    __table_args__ = (UniqueConstraint("paper_id", name="uq_paper_arxiv_id"),)
