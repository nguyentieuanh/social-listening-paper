from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class TrendReportRecord(Base):
    __tablename__ = "trend_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    query: Mapped[str] = mapped_column(Text)
    granularity: Mapped[str] = mapped_column(String(16))
    date_ref: Mapped[str] = mapped_column(String(32))
    report_json: Mapped[str] = mapped_column(Text)         # serialized TrendReport
    is_partial: Mapped[bool] = mapped_column(default=False)
    agent_steps_used: Mapped[int] = mapped_column(Integer)
    generated_at: Mapped[datetime] = mapped_column(DateTime)
