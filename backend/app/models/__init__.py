"""Importing every model here registers it on Base.metadata.

Alembic and the test setup import `app.models` to see all tables.
"""
from app.models.account import Account
from app.models.base import Base
from app.models.character import Character, InventoryItem
from app.models.event import WorldEvent
from app.models.inheritance import CharterSnapshot, InheritedCondition
from app.models.memory import MemoryLink, MemorySeed
from app.models.society import Decision, Mission, Project, ProjectContribution, Vote
from app.models.structure import Structure
from app.models.telemetry import TelemetryEvent
from app.models.world import Charter, Colony, World

__all__ = [
    "Base",
    "Account",
    "World",
    "Colony",
    "Charter",
    "Character",
    "InventoryItem",
    "Structure",
    "WorldEvent",
    "MemorySeed",
    "MemoryLink",
    "CharterSnapshot",
    "InheritedCondition",
    "Decision",
    "Vote",
    "Project",
    "ProjectContribution",
    "Mission",
    "TelemetryEvent",
]
