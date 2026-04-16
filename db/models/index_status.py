from datetime import datetime, timezone

from sqlalchemy import DateTime, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class IndexStatus(Base):
    __tablename__ = "index_status"

    paper_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    indexed_at: Mapped[datetime] = mapped_column(DateTime)
    chunk_ids: Mapped[str] = mapped_column(String(512))   # JSON list of chunk IDs
