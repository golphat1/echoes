"""Stage 4: how settlers act together.

Decision            -> one vote held in one Charter (e.g. the Water Decision).
Vote                -> one settler's choice in a Decision.
Project             -> a structure many settlers fund together. Survives seals.
ProjectContribution -> materials one settler put into a Project.
Mission             -> a goal handed to a Charter by its inheritance.
"""
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin


class Decision(IdMixin, Base):
    __tablename__ = "decisions"
    __table_args__ = (UniqueConstraint("charter_id", "decision_key", name="uq_decision_charter_key"),)

    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False)
    decision_key: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="open", nullable=False)  # open | closed
    result: Mapped[str | None] = mapped_column(String(20), nullable=True)
    counts: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    # Colony changes applied when the result took effect, so a later Charter
    # that overturns this decision can reverse exactly these.
    applied_effects: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Vote(IdMixin, Base):
    __tablename__ = "votes"
    __table_args__ = (UniqueConstraint("decision_id", "character_id", name="uq_vote_decision_character"),)

    decision_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("decisions.id"), nullable=False, index=True)
    character_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("characters.id"), nullable=False)
    option: Mapped[str] = mapped_column(String(20), nullable=False)


class Project(IdMixin, Base):
    __tablename__ = "projects"

    colony_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("colonies.id"), nullable=False, index=True)
    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False)  # started in
    started_by_character_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("characters.id"), nullable=False)
    structure_type: Mapped[str] = mapped_column(String(30), nullable=False)
    cost: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="active", nullable=False)  # active | completed
    structure_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("structures.id"), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProjectContribution(IdMixin, Base):
    __tablename__ = "project_contributions"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False, index=True)
    character_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("characters.id"), nullable=False)
    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False)
    resource: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)


class Mission(IdMixin, Base):
    __tablename__ = "missions"

    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False, index=True)
    mission_type: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    target: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="open", nullable=False)  # open | completed
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by_character_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("characters.id"), nullable=True)
    completed_event_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("world_events.id"), nullable=True)
