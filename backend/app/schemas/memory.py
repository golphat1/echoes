"""Shapes for the Memory Archive."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MemorySeedBrief(BaseModel):
    """Short form, returned with a command so the client can show
    "The Witness recorded: The first Well"."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    seed_type: str
    title: str
    significance: int


class MemorySeedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    charter_id: uuid.UUID
    source_event_id: uuid.UUID | None
    seed_type: str
    category: str
    title: str
    summary: str
    significance: int
    factors: dict[str, int]
    participants: list[str]
    day: int
    created_at: datetime


class MemoryLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_seed_id: uuid.UUID
    to_seed_id: uuid.UUID
    link_type: str


class ArchiveOut(BaseModel):
    """A colony's whole history: the nodes (seeds) and edges (links) of the graph."""

    colony_id: uuid.UUID
    seeds: list[MemorySeedOut]
    links: list[MemoryLinkOut]


class LinkedSeed(BaseModel):
    link_type: str
    seed: MemorySeedBrief


class MemorySeedDetail(MemorySeedOut):
    """One seed plus its neighbours: answers "why did this happen?" (causes)
    and "what did it lead to?" (consequences)."""

    causes: list[LinkedSeed]
    consequences: list[LinkedSeed]
