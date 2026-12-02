"""Importing every model here registers it on Base.metadata.

Alembic and the test setup import `app.models` to see all tables.
"""
from app.models.base import Base
from app.models.character import Character, InventoryItem
from app.models.event import WorldEvent
from app.models.structure import Structure
from app.models.world import Charter, Colony, World

__all__ = [
    "Base",
    "World",
    "Colony",
    "Charter",
    "Character",
    "InventoryItem",
    "Structure",
    "WorldEvent",
]
