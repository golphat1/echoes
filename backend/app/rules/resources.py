"""Gathering rules. Pure functions: no database, no FastAPI.

Values come from the Stage 0 Water Project spec and are starting tuning values.
"""
from dataclasses import dataclass

from app.rules.errors import RuleViolation

RESOURCES: tuple[str, ...] = ("timber", "stone", "fibre", "metal")

# Where each resource is gathered.
SOURCES: dict[str, str] = {
    "forest": "timber",
    "quarry": "stone",
    "riverbank": "fibre",
    "ruins": "metal",
}

# How much one gather command yields.
GATHER_AMOUNT: dict[str, int] = {"timber": 5, "stone": 5, "fibre": 5, "metal": 3}

# Metal is salvage from the ruined pump station: finite per Charter.
METAL_LIMIT_PER_CHARTER = 60


@dataclass(frozen=True)
class GatherPlan:
    resource: str
    amount: int


def plan_gather(source: str, metal_salvaged: int) -> GatherPlan:
    """Decide what a gather command yields, or raise RuleViolation.

    metal_salvaged: metal already taken from the ruins this Charter.
    """
    resource = SOURCES.get(source)
    if resource is None:
        raise RuleViolation(
            "unknown_source",
            f"There is nothing to gather at '{source}'.",
            {"valid_sources": sorted(SOURCES)},
        )

    amount = GATHER_AMOUNT[resource]

    if resource == "metal":
        remaining = METAL_LIMIT_PER_CHARTER - metal_salvaged
        if remaining <= 0:
            raise RuleViolation(
                "source_exhausted",
                "The ruins have been stripped of usable metal for this Charter.",
                {"source": source},
            )
        amount = min(amount, remaining)

    return GatherPlan(resource=resource, amount=amount)
