"""Structures built in a colony. They outlive the Charter that built them."""
import uuid

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin


class Structure(IdMixin, Base):
    __tablename__ = "structures"

    colony_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("colonies.id"), nullable=False, index=True)
    # Which Charter built it: needed later for history and inheritance.
    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False)
    built_by_character_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("characters.id"), nullable=False
    )
    structure_type: Mapped[str] = mapped_column(String(30), nullable=False)
    condition: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
