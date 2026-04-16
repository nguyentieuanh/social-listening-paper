from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class TopicCooccurrence(Base):
    __tablename__ = "topic_cooccurrence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    topic_a: Mapped[str] = mapped_column(String(255), nullable=False)
    topic_b: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_count: Mapped[int] = mapped_column(Integer, default=0)
    jaccard: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime)

    __table_args__ = (
        UniqueConstraint("topic_a", "topic_b", name="uq_cooc_pair"),
        # topic_a < topic_b alphabetically — enforce in application code before insert
    )
