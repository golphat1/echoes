"""Memory Seeds and the causal links between them: the Witness's record.

MemorySeed  -> one significant moment in a colony's history.
MemoryLink  -> a directed edge: from_seed --(caused / worsened / ...)--> to_seed.

Together they form the Causal Memory Graph from the Stage 0 design. It lives
in two ordinary PostgreSQL tables; no graph database is needed at this scale.

Like world events, seeds and links are only ever inserted, never edited.
"""
import uuid

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin

LINK_TYPES = ("caused", "enabled", "worsened", "repaired")


class MemorySeed(IdMixin, Base):
    __tablename__ = "memory_seeds"
    __table_args__ = (Index("ix_memory_seeds_colony_type", "colony_id", "seed_type"),)

    colony_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("colonies.id"), nullable=False)
    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False)
    # The world event that produced this seed. Nullable because later stages
    # create seeds at Charter seal time (e.g. abandoned projects) with no single event.
    source_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("world_events.id"), nullable=True, index=True
    )
    # Stage 4: the structure this memory is about, so a repair can find
    # the earlier "stopped working" memory of the same structure.
    structure_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("structures.id"), nullable=True)
    seed_type: Mapped[str] = mapped_column(String(40), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    significance: Mapped[int] = mapped_column(Integer, nullable=False)
    factors: Mapped[dict] = mapped_column(JSON, nullable=False)      # the six scores, kept for transparency
    participants: Mapped[list] = mapped_column(JSON, nullable=False)  # character ids as strings
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    visibility: Mapped[str] = mapped_column(String(20), default="world_archive", nullable=False)


class MemoryLink(IdMixin, Base):
    __tablename__ = "memory_links"
    __table_args__ = (
        UniqueConstraint("from_seed_id", "to_seed_id", "link_type", name="uq_memory_link"),
        CheckConstraint("from_seed_id <> to_seed_id", name="ck_memory_link_not_self"),
    )

    from_seed_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("memory_seeds.id"), nullable=False, index=True)
    to_seed_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("memory_seeds.id"), nullable=False, index=True)
    link_type: Mapped[str] = mapped_column(String(20), nullable=False)
