"""Community projects: structures many settlers fund together.

A project needs the structure's full build cost. Anyone in the colony's open
Charter can contribute materials. When every material is fully funded, the
structure is built. Projects survive a Charter seal with their progress kept,
so the next cohort can finish what the last one started.
"""
from collections.abc import Mapping

from app.rules.errors import RuleViolation

# At seal time, an unfinished project at least this far along becomes a
# Memory Seed ("Unfinished: Pump House"). Below that, it is quietly carried.
ABANDON_SEED_THRESHOLD = 25


def remaining(cost: Mapping[str, int], contributed: Mapping[str, int]) -> dict[str, int]:
    return {r: need - contributed.get(r, 0) for r, need in cost.items() if contributed.get(r, 0) < need}


def plan_contribution(
    *,
    cost: Mapping[str, int],
    contributed: Mapping[str, int],
    resource: str,
    amount: int,
    have: int,
) -> int:
    """How much of `amount` is accepted. Never overfills a project."""
    still_needed = remaining(cost, contributed).get(resource, 0)
    if still_needed == 0:
        raise RuleViolation(
            "resource_not_needed",
            f"This project does not need any more {resource}.",
            {"remaining": remaining(cost, contributed)},
        )
    accepted = min(amount, still_needed)
    if have < accepted:
        raise RuleViolation(
            "insufficient_resources",
            f"You only have {have} {resource}.",
            {"missing": {resource: accepted - have}},
        )
    return accepted


def progress(cost: Mapping[str, int], contributed: Mapping[str, int]) -> int:
    """Percent funded, 0-100, rounded down."""
    total = sum(cost.values())
    funded = sum(min(contributed.get(r, 0), need) for r, need in cost.items())
    return funded * 100 // total if total else 100


def is_complete(cost: Mapping[str, int], contributed: Mapping[str, int]) -> bool:
    return not remaining(cost, contributed)
