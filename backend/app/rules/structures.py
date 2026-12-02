"""Construction rules. Pure functions: no database, no FastAPI."""
from collections.abc import Mapping, Set
from dataclasses import dataclass, field

from app.rules.errors import RuleViolation


@dataclass(frozen=True)
class StructureSpec:
    key: str
    name: str
    cost: dict[str, int]
    # Changes applied to Colony columns when built, e.g. {"water_supply": 10}.
    effects: dict[str, int]
    # An unlock required on the Charter, e.g. "decision:industrial". None = always allowed.
    requires: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)


STRUCTURES: dict[str, StructureSpec] = {
    "well": StructureSpec(
        key="well",
        name="Well",
        cost={"stone": 10, "timber": 5},
        effects={"water_supply": 10},
    ),
    "cistern": StructureSpec(
        key="cistern",
        name="Cistern",
        cost={"stone": 20, "timber": 10},
        effects={"water_storage": 100},
    ),
    "irrigated_plot": StructureSpec(
        key="irrigated_plot",
        name="Irrigated plot",
        cost={"timber": 10, "fibre": 5},
        effects={"food_production": 8, "water_demand": 4},
    ),
    "pump_house": StructureSpec(
        key="pump_house",
        name="Pump House",
        cost={"metal": 30, "stone": 20},
        effects={"water_supply": 40, "river_health_drift": -2},
        requires="decision:industrial",
    ),
    "filter_bed": StructureSpec(
        key="filter_bed",
        name="Filter Bed",
        cost={"stone": 15, "fibre": 10},
        effects={"river_health_drift": 1},
        requires="research:filtration",
    ),
}


def check_available(structure_key: str, unlocks: Set[str]) -> StructureSpec:
    """Does the structure exist, and is it unlocked for this Charter?

    Shared by solo building (plan_build) and community projects (Stage 4).
    """
    spec = STRUCTURES.get(structure_key)
    if spec is None:
        raise RuleViolation(
            "unknown_structure",
            f"'{structure_key}' is not something the colony knows how to build.",
            {"valid_structures": sorted(STRUCTURES)},
        )

    if spec.requires and spec.requires not in unlocks:
        raise RuleViolation(
            "structure_locked",
            f"{spec.name} is not available yet.",
            {"requires": spec.requires},
        )
    return spec


def missing_resources(cost: Mapping[str, int], inventory: Mapping[str, int]) -> dict[str, int]:
    return {
        resource: needed - inventory.get(resource, 0)
        for resource, needed in cost.items()
        if inventory.get(resource, 0) < needed
    }


def plan_build(structure_key: str, inventory: Mapping[str, int], unlocks: Set[str]) -> StructureSpec:
    """Check whether a structure can be built, or raise RuleViolation.

    Checks run in a fixed order so the player gets the most useful message:
    1. does the structure exist  2. is it unlocked  3. can they afford it.
    """
    spec = check_available(structure_key, unlocks)

    missing = missing_resources(spec.cost, inventory)
    if missing:
        raise RuleViolation(
            "insufficient_resources",
            f"Not enough materials to build a {spec.name}.",
            {"missing": missing, "cost": spec.cost},
        )

    return spec


# --------------------------------------------------------------------------- #
# Repair (Stage 4)
# --------------------------------------------------------------------------- #

REPAIR_COST_SHARE = 0.5   # repairing costs half the build cost, rounded up
FULL_CONDITION = 100


def repair_cost(structure_key: str) -> dict[str, int]:
    """Half the build cost, rounded up: a Well (10 stone, 5 timber) -> 5 stone, 3 timber."""
    spec = STRUCTURES[structure_key]
    return {resource: -(-amount // 2) for resource, amount in spec.cost.items()}


def plan_repair(structure_key: str, condition: int, inventory: Mapping[str, int]) -> dict[str, int]:
    """Return the repair cost, or raise RuleViolation."""
    spec = STRUCTURES[structure_key]
    if condition >= FULL_CONDITION:
        raise RuleViolation("structure_intact", f"This {spec.name} needs no repair.")

    cost = repair_cost(structure_key)
    missing = missing_resources(cost, inventory)
    if missing:
        raise RuleViolation(
            "insufficient_resources",
            f"Not enough materials to repair the {spec.name}.",
            {"missing": missing, "cost": cost},
        )
    return cost
