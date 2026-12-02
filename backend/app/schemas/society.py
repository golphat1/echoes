"""Shapes for decisions, projects and missions (Stage 4)."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.memory import MemorySeedBrief
from app.schemas.world import ColonyState


class DecisionOut(BaseModel):
    id: uuid.UUID
    charter_id: uuid.UUID
    decision_key: str
    status: str            # open | closed | expired
    result: str | None
    counts: dict[str, int]  # live tally while open, final once closed
    closed_at: datetime | None


class DecisionCloseResult(BaseModel):
    decision: DecisionOut
    memory: MemorySeedBrief
    previous_result: str | None
    unlocks: list[str]
    colony: ColonyState


class ProjectOut(BaseModel):
    id: uuid.UUID
    charter_id: uuid.UUID
    structure_type: str
    status: str
    cost: dict[str, int]
    contributed: dict[str, int]
    remaining: dict[str, int]
    progress: int
    contributor_count: int
    structure_id: uuid.UUID | None


class MissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    charter_id: uuid.UUID
    mission_type: str
    title: str
    description: str
    target: dict
    status: str
    completed_at: datetime | None
    completed_by_character_id: uuid.UUID | None
