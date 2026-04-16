from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class ReportCache(Base):
    """
    Validated trend report cache.
    Keyed by (granularity, date_ref) — one cached result per period.
    Only inserted when validation_score >= threshold (or no_llm_mode).
    Subsequent queries for the same period are served from here without re-running the pipeline.
    """

    __tablename__ = "report_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    granularity: Mapped[str] = mapped_column(String(16), nullable=False)
    date_ref: Mapped[str] = mapped_column(String(32), nullable=False)
    report_json: Mapped[str] = mapped_column(Text, nullable=False)   # serialized TrendReport
    validation_score: Mapped[float] = mapped_column(Float, default=0.0)
    validation_notes: Mapped[str] = mapped_column(Text, default="")  # LLM rationale
    web_evidence: Mapped[str] = mapped_column(Text, default="")      # web search snippets used
    llm_used: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    __table_args__ = (
        UniqueConstraint("granularity", "date_ref", name="uq_report_cache_period"),
    )
