from datetime import date

from sqlalchemy import Date, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class TopicRecord(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    granularity: Mapped[str] = mapped_column(String(16))   # "fine" | "coarse"
    paper_count: Mapped[int] = mapped_column(Integer, default=0)
    first_seen: Mapped[date] = mapped_column(Date)
    last_seen: Mapped[date] = mapped_column(Date)
    monthly_counts: Mapped[str] = mapped_column(Text)  # JSON: {"2026-04": 12, ...}

    __table_args__ = (UniqueConstraint("label", "granularity", name="uq_topic_label_gran"),)
