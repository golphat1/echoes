"""World, Colony and Charter: the places and time windows of the game.

World   -> the setting (Aurelia). One in the prototype.
Colony  -> one persistent settlement. Its environment values live here.
Charter -> one time window in a colony's life, played by one cohort.
"""
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin


class World(IdMixin, Base):
    __tablename__ = "worlds"

    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)

    colonies: Mapped[list["Colony"]] = relationship(back_populates="world")


class Colony(IdMixin, Base):
    __tablename__ = "colonies"

    world_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("worlds.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)

    # --- Environment and settlement state (starting values from Stage 0) ---
    day: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    stage: Mapped[str] = mapped_column(String(20), default="shelter", nullable=False)
    water_supply: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    water_demand: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    water_storage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # capacity (Cisterns)
    water_stored: Mapped[int] = mapped_column(Integer, default=0, nullable=False)   # Stage 5: water held
    water_secure_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # Stage 5: streak
    food_stock: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    food_production: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    river_health: Mapped[int] = mapped_column(Integer, default=70, nullable=False)
    river_health_drift: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    world: Mapped[World] = relationship(back_populates="colonies")
    charters: Mapped[list["Charter"]] = relationship(back_populates="colony")


class Charter(IdMixin, Base):
    __tablename__ = "charters"
    __table_args__ = (UniqueConstraint("colony_id", "number", name="uq_charter_colony_number"),)

    colony_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("colonies.id"), nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="open", nullable=False)  # open | sealed
    metal_salvaged: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Unlocks such as "decision:industrial" or "research:filtration".
    # Empty in Stage 1; the vote and research systems fill it later.
    unlocks: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    sealed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    colony: Mapped[Colony] = relationship(back_populates="charters")
