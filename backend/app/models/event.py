"""World events: the raw history the Memory Engine will later read.

Rules:
- Every ACCEPTED command writes exactly one event. Rejected commands write none.
- Events are never updated or deleted by application code (immutable history).
- (character_id, client_command_id) is unique. If the client retries a request,
  the second attempt finds the first event instead of applying effects twice.
  This is what "idempotent" means.
"""
import uuid

from sqlalchemy import JSON, ForeignKey, Index, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin


class WorldEvent(IdMixin, Base):
    __tablename__ = "world_events"
    __table_args__ = (
        UniqueConstraint("character_id", "client_command_id", name="uq_event_character_command"),
        Index("ix_world_events_charter_type", "charter_id", "command_type"),
    )

    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False)
    character_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("characters.id"), nullable=False)
    client_command_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    command_type: Mapped[str] = mapped_column(String(30), nullable=False)
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)   # what was asked
    effects: Mapped[dict] = mapped_column(JSON, nullable=False)   # what actually changed
