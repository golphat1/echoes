"""Inheritance rules: what the next Charter receives when one is sealed.

Pure functions only. app/services/charter_service.py gathers the data,
calls these, and saves the results.

From the Stage 0 generation rule:
  - Every structure carries over at 90% of its condition.
  - A structure below 50% condition stops working until repaired:
    its effects are removed from the colony.
  - Environment values carry over exactly as left.
  - Decisions (Charter unlocks) stay binding.
  - Each inheritance is explained to the new cohort as InheritedConditions.
"""
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.rules.simulation import FOOD_PER_DAY
from app.rules.structures import STRUCTURES

CONDITION_DECAY = 0.9
WORKING_THRESHOLD = 50
RIVER_UNHEALTHY_BELOW = 40


# --------------------------------------------------------------------------- #
# Structure decay
# --------------------------------------------------------------------------- #


def decay(condition: int) -> int:
    """Condition after one Charter gap. Rounds down: 100 -> 90, 55 -> 49."""
    return int(condition * CONDITION_DECAY)


def is_working(condition: int) -> bool:
    return condition >= WORKING_THRESHOLD


@dataclass(frozen=True)
class StructureChange:
    structure_type: str
    condition_before: int
    condition_after: int
    structure_id: str = ""  # Stage 4: so a failure seed and repair mission can name it

    @property
    def newly_failed(self) -> bool:
        return is_working(self.condition_before) and not is_working(self.condition_after)

    @property
    def working(self) -> bool:
        return is_working(self.condition_after)


def effects_lost(changes: Sequence[StructureChange]) -> dict[str, int]:
    """Colony deltas to undo for structures that just stopped working.

    A failed Well no longer supplies its +10 water, so the colony gets -10.
    """
    lost: dict[str, int] = {}
    for change in changes:
        if change.newly_failed:
            for column, delta in STRUCTURES[change.structure_type].effects.items():
                lost[column] = lost.get(column, 0) - delta
    return lost


# --------------------------------------------------------------------------- #
# Inherited conditions: how the inheritance is explained to the next cohort
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class ConditionPlan:
    condition_type: str
    title: str
    description: str
    data: dict = field(default_factory=dict)
    source_seed_id: str | None = None


def plan_conditions(
    *,
    from_charter_number: int,
    colony: Mapping[str, int | str],
    changes: Sequence[StructureChange],
    first_seed_by_type: Mapping[str, str],
    latest_water_seed_id: str | None,
    projects: Sequence["UnfinishedProject"] = (),
) -> list[ConditionPlan]:
    """Turn the sealed world into a short list of facts for the new cohort.

    colony             -> colony values AFTER decay and lost effects
    first_seed_by_type -> structure_type -> id of its "The first X" Memory Seed
    projects           -> Stage 4: unfinished community projects carried over
    """
    plans: list[ConditionPlan] = []

    # --- structures, grouped by type ---
    if not changes:
        plans.append(ConditionPlan(
            condition_type="untouched_land",
            title="Untouched land",
            description=f"Charter {from_charter_number} left no structures behind.",
        ))

    by_type: dict[str, list[StructureChange]] = {}
    for change in changes:
        by_type.setdefault(change.structure_type, []).append(change)

    for structure_type, group in by_type.items():
        name = STRUCTURES[structure_type].name
        count = len(group)
        failed = sum(1 for c in group if not c.working)
        average = round(sum(c.condition_after for c in group) / count)

        title = f"{count} {name}{'s' if count != 1 else ''} from Charter {from_charter_number}"
        description = f"Built by an earlier Charter. Average condition {average}%."
        if failed:
            description += f" {failed} no longer work{'s' if failed == 1 else ''} and need{'s' if failed == 1 else ''} repair."

        plans.append(ConditionPlan(
            condition_type="inherited_structures",
            title=title,
            description=description,
            data={"structure_type": structure_type, "count": count,
                  "average_condition": average, "failed": failed},
            source_seed_id=first_seed_by_type.get(structure_type),
        ))

    # --- water ---
    supply, demand = colony["water_supply"], colony["water_demand"]
    if supply < demand:
        plans.append(ConditionPlan(
            condition_type="water_shortage",
            title="Water shortage",
            description=f"Water supply ({supply}) is below demand ({demand}). "
                        f"The colony needs {demand - supply} more per day.",
            data={"water_supply": supply, "water_demand": demand, "gap": demand - supply},
            source_seed_id=latest_water_seed_id,
        ))
    else:
        plans.append(ConditionPlan(
            condition_type="water_secure",
            title="Enough water",
            description=f"Water supply ({supply}) covers demand ({demand}).",
            data={"water_supply": supply, "water_demand": demand},
            source_seed_id=latest_water_seed_id,
        ))

    # --- river ---
    if colony["river_health"] < RIVER_UNHEALTHY_BELOW:
        plans.append(ConditionPlan(
            condition_type="river_unhealthy",
            title="A sick river",
            description=f"River health is {colony['river_health']} of 100. River water must be filtered before use.",
            data={"river_health": colony["river_health"]},
        ))

    # --- food (Stage 5) ---
    if food_running_low(colony):
        food, grown = colony["food_stock"], colony.get("food_production", 0)
        plans.append(ConditionPlan(
            condition_type="food_running_low",
            title="Food is running low",
            description=f"The colony has {food} food, grows {grown} a day and eats {FOOD_PER_DAY}.",
            data={"food_stock": food, "food_production": grown, "food_per_day": FOOD_PER_DAY},
        ))

    # --- unfinished projects (Stage 4) ---
    for project in projects:
        name = STRUCTURES[project.structure_type].name
        plans.append(ConditionPlan(
            condition_type="unfinished_project",
            title=f"An unfinished {name}",
            description=f"Charter {from_charter_number} left a {name} project {project.progress}% funded. "
                        f"Its materials are still there.",
            data={"project_id": project.project_id, "structure_type": project.structure_type,
                  "progress": project.progress},
            source_seed_id=project.seed_id,
        ))

    return plans


def food_running_low(colony: Mapping) -> bool:
    """Less than 3 days of food left, and crops can't feed the colony."""
    food = colony.get("food_stock")
    if food is None:  # callers without food data (Stage 3 tests) skip this check
        return False
    return food < 3 * FOOD_PER_DAY and colony.get("food_production", 0) < FOOD_PER_DAY


# --------------------------------------------------------------------------- #
# Stage 4: failures and unfinished projects at seal time
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class UnfinishedProject:
    project_id: str
    structure_type: str
    progress: int
    seed_id: str | None = None  # set when the project earned an "Unfinished" seed


def describe_failure(structure_type: str, charter_number: int, condition: int) -> tuple[str, str]:
    """Title and summary for a "stopped working" Memory Seed."""
    spec = STRUCTURES[structure_type]
    lost = ", ".join(f"{column.replace('_', ' ')} {delta:+d}" for column, delta in
                     {c: -d for c, d in spec.effects.items()}.items())
    return (
        f"A {spec.name} stopped working",
        f"At the end of Charter {charter_number}, a {spec.name} fell to {condition}% condition "
        f"and stopped working ({lost}).",
    )


def describe_unfinished(structure_type: str, charter_number: int, progress: int) -> tuple[str, str]:
    """Title and summary for an "Unfinished" project Memory Seed."""
    name = STRUCTURES[structure_type].name
    return (
        f"Unfinished: {name}",
        f"Charter {charter_number} ended with a {name} project {progress}% funded.",
    )


# --------------------------------------------------------------------------- #
# The seal-time Memory Seed
# --------------------------------------------------------------------------- #


def summarise_charter(
    *,
    number: int,
    day: int,
    settler_count: int,
    built_types: Sequence[str],
    colony: Mapping[str, int | str],
) -> tuple[str, str]:
    """Title and summary for the "end of Charter N" Memory Seed."""
    title = f"The end of Charter {number}"

    counts = Counter(built_types)
    if counts:
        parts = [f"{n} {STRUCTURES[t].name}{'s' if n != 1 else ''}" for t, n in counts.items()]
        built = "They built " + _join(parts) + "."
    else:
        built = "They built nothing."

    settlers = f"{settler_count} settler{'s' if settler_count != 1 else ''}"
    summary = (
        f"Charter {number} ended on day {day} with {settlers}. {built} "
        f"Water supply stood at {colony['water_supply']} against a demand of {colony['water_demand']}."
    )
    return title, summary


def _join(parts: list[str]) -> str:
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]
