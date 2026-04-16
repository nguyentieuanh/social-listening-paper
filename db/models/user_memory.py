from datetime import datetime, timezone

from sqlalchemy import DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db.engine import Base


class UserMemory(Base):
    __tablename__ = "user_memory"

    user_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    memory_json: Mapped[str] = mapped_column(Text)    # serialized preferences/corrections
    updated_at: Mapped[datetime] = mapped_column(DateTime)
