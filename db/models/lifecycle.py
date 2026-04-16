from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class TopicLifecycle(Base):
    __tablename__ = "topic_lifecycle"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    topic_label: Mapped[str] = mapped_column(String(255))
    bimonth: Mapped[str] = mapped_column(String(16))          # "2026-03/04"
    phase: Mapped[str] = mapped_column(String(64))
    peak_proportion: Mapped[float] = mapped_column(Float)
    current_proportion: Mapped[float] = mapped_column(Float)
    delta: Mapped[float] = mapped_column(Float)               # δ = cur/peak
    ols_slope_6m: Mapped[float] = mapped_column(Float)        # β
    recent_fraction: Mapped[float] = mapped_column(Float)     # ρ
    months_active: Mapped[int] = mapped_column(Integer)
    total_papers: Mapped[int] = mapped_column(Integer)
    computed_at: Mapped[datetime] = mapped_column(DateTime)
