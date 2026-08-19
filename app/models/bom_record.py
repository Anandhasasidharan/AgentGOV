import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Integer, DateTime, JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class BOMRecord(Base):
    __tablename__ = "bom_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    agent_id: Mapped[str] = mapped_column(String(36), ForeignKey("agents.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    spdx_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    cyclonedx_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    canonical_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
