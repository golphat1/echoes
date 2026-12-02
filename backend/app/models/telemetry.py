"""Client-reported engagement events (Stage 9), used only for playtest metrics.

These are things the server can't see on its own, because they don't change
the world: opening the archive, reading a memory, following a history link.
Each row belongs to an account and, when given, the character and Charter.
"""
import uuid

from sqlalchemy import JSON, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin


class TelemetryEvent(IdMixin, Base):
    __tablename__ = "telemetry_events"
    __table_args__ = (Index("ix_telemetry_charter_type", "charter_id", "event_type"),)

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    character_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("characters.id"), nullable=True)
    charter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("charters.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)
