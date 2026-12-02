"""Inherited missions: concrete goals the next cohort is given at seal time.

They are derived from the inherited world, never invented:
  water shortage    -> "Close the water gap"
  failed structure  -> "Repair the Well"
  unfinished project-> "Finish the Pump House"

Completion is checked after every accepted command against the real world state.
"""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.rules.inheritance import food_running_low
from app.rules.simulation import FOOD_PER_DAY
from app.rules.structures import STRUCTURES


@dataclass(frozen=True)
class MissionPlan:
    mission_type: str
    title: str
    description: str
    target: dict = field(default_factory=dict)


@dataclass(frozen=True)
class FailedStructure:
    structure_id: str
    structure_type: str


@dataclass(frozen=True)
class OpenProject:
    project_id: str
    structure_type: str
    progress: int


def plan_missions(
    *,
    from_charter_number: int,
    colony: Mapping[str, int],
    failed: Sequence[FailedStructure],
    projects: Sequence[OpenProject],
) -> list[MissionPlan]:
    plans: list[MissionPlan] = []

    supply, demand = colony["water_supply"], colony["water_demand"]
    if supply < demand:
        plans.append(MissionPlan(
            mission_type="close_water_gap",
            title="Close the water gap",
            description=f"Raise water supply to meet demand ({demand}). The colony is {demand - supply} short.",
        ))

    if food_running_low(colony):
        plans.append(MissionPlan(
            mission_type="feed_colony",
            title="Feed the colony",
            description=f"Grow at least {FOOD_PER_DAY} food a day. Irrigated plots grow 8 each.",
        ))

    for structure in failed:
        name = STRUCTURES[structure.structure_type].name
        plans.append(MissionPlan(
            mission_type="repair_structure",
            title=f"Repair the {name}",
            description=f"A {name} stopped working at the end of Charter {from_charter_number}.",
            target={"structure_id": structure.structure_id},
        ))

    for project in projects:
        name = STRUCTURES[project.structure_type].name
        plans.append(MissionPlan(
            mission_type="finish_project",
            title=f"Finish the {name}",
            description=f"Charter {from_charter_number} left it {project.progress}% funded.",
            target={"project_id": project.project_id},
        ))

    return plans


@dataclass(frozen=True)
class WorldState:
    water_supply: int
    water_demand: int
    structure_conditions: Mapping[str, int]   # structure id -> condition
    project_statuses: Mapping[str, str]        # project id -> status
    food_production: int = 0                   # Stage 5


def is_complete(mission_type: str, target: Mapping[str, str], world: WorldState) -> bool:
    if mission_type == "close_water_gap":
        return world.water_supply >= world.water_demand
    if mission_type == "repair_structure":
        return world.structure_conditions.get(target["structure_id"], 0) >= 50
    if mission_type == "finish_project":
        return world.project_statuses.get(target["project_id"]) == "completed"
    if mission_type == "feed_colony":
        return world.food_production >= FOOD_PER_DAY
    return False
