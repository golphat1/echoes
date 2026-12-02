"""Shapes for Charters, sealing and inheritance."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.memory import MemorySeedBrief
from app.schemas.society import MissionOut


class CharterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    colony_id: uuid.UUID
    number: int
    status: str
    unlocks: list[str]
    metal_salvaged: int
    created_at: datetime
    sealed_at: datetime | None


class SnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    charter_id: uuid.UUID
    colony_state: dict
    structures: list[dict]
    settler_count: int
    seed_count: int
    created_at: datetime


class InheritedConditionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    condition_type: str
    title: str
    description: str
    data: dict
    source_seed_id: uuid.UUID | None


class SealResult(BaseModel):
    sealed_charter: CharterOut
    snapshot: SnapshotOut
    seal_memory: MemorySeedBrief
    next_charter: CharterOut
    inherited_conditions: list[InheritedConditionOut]
    missions: list[MissionOut] = []  # Stage 4: goals handed to the next cohort


class InheritanceOut(BaseModel):
    """What a Charter received. Empty for Charter 1, which inherited nothing."""

    charter_id: uuid.UUID
    from_charter_id: uuid.UUID | None
    previous_snapshot: SnapshotOut | None
    conditions: list[InheritedConditionOut]
