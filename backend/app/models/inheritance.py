"""Records created when a Charter is sealed.

CharterSnapshot     -> the world exactly as the cohort left it (before decay).
                       One per sealed Charter. Never changed afterwards.
InheritedCondition  -> one plain-language fact the NEXT Charter starts with,
                       optionally pointing at the Memory Seed that explains it.
"""
import uuid

from sqlalchemy import JSON, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin


class CharterSnapshot(IdMixin, Base):
    __tablename__ = "charter_snapshots"

    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), unique=True, nullable=False)
    colony_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("colonies.id"), nullable=False)
    colony_state: Mapped[dict] = mapped_column(JSON, nullable=False)   # all colony values at seal
    structures: Mapped[list] = mapped_column(JSON, nullable=False)     # [{id, type, condition, charter_id}]
    settler_count: Mapped[int] = mapped_column(Integer, nullable=False)
    seed_count: Mapped[int] = mapped_column(Integer, nullable=False)


class InheritedCondition(IdMixin, Base):
    __tablename__ = "inherited_conditions"

    # The Charter that RECEIVES this condition.
    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False, index=True)
    # The Charter that LEFT it behind.
    from_charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False)
    condition_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)
    source_seed_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("memory_seeds.id"), nullable=True)
