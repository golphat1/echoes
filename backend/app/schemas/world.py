"""Response/request shapes for worlds, colonies, characters and events."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Background = Literal["explorer", "builder", "researcher", "cultivator", "mechanic", "mediator"]


class BootstrapResponse(BaseModel):
    world_id: uuid.UUID
    colony_id: uuid.UUID
    charter_id: uuid.UUID


class ColonyState(BaseModel):
    """The colony values a client needs to draw the HUD."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    day: int
    stage: str
    water_supply: int
    water_demand: int
    water_storage: int
    water_stored: int
    water_secure_days: int
    food_stock: int
    food_production: int
    river_health: int
    river_health_drift: int


class StructureOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    structure_type: str
    condition: int
    charter_id: uuid.UUID
    built_by_character_id: uuid.UUID


class ColonySummary(BaseModel):
    """One entry in the public colony list (Stage 7: how a client finds its world)."""

    id: uuid.UUID
    name: str
    world_name: str
    day: int
    stage: str
    current_charter_id: uuid.UUID | None
    current_charter_number: int | None


class ColonyOut(ColonyState):
    structures: list[StructureOut]


class CharacterCreate(BaseModel):
    charter_id: uuid.UUID
    name: str = Field(min_length=1, max_length=40)
    background: Background
    # Optional: a character from a sealed Charter of the same colony.
    ancestor_id: uuid.UUID | None = None


class CharacterOut(BaseModel):
    id: uuid.UUID
    charter_id: uuid.UUID
    name: str
    background: str
    ancestor_id: uuid.UUID | None
    account_id: uuid.UUID | None
    inventory: dict[str, int]


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    character_id: uuid.UUID
    command_type: str
    day: int
    payload: dict
    effects: dict
    created_at: datetime
