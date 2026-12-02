"""Significance scoring: how much does an event matter to history?

Formula from the Stage 0 design document:

    S = 0.25 impact + 0.20 novelty + 0.20 consequence
      + 0.15 effort + 0.10 participation + 0.10 duration

Each factor is 0-100, so S is 0-100. Candidates scoring at least
SEED_THRESHOLD become Memory Seeds (unless a trigger marks them "always").

Everything here is a starting tuning value. Change numbers, rerun
tests/test_significance.py, and you can see exactly what moved.
"""
from collections.abc import Mapping

WEIGHTS: dict[str, float] = {
    "impact": 0.25,
    "novelty": 0.20,
    "consequence": 0.20,
    "effort": 0.15,
    "participation": 0.10,
    "duration": 0.10,
}

SEED_THRESHOLD = 40

# How many impact points one unit of change in a colony value is worth.
# Different values live on different scales (storage is in hundreds, river
# drift in single digits), so each gets its own weight.
IMPACT_PER_UNIT: dict[str, float] = {
    "water_supply": 5,
    "water_demand": 5,
    "water_storage": 0.5,
    "food_production": 6,
    "river_health": 3,
    "river_health_drift": 25,
}


def clamp(value: float) -> int:
    """Keep a factor inside 0-100 and make it a whole number."""
    return int(max(0, min(100, round(value))))


def impact_from_deltas(deltas: Mapping[str, int]) -> int:
    """Size of the change to shared colony values."""
    return clamp(sum(abs(delta) * IMPACT_PER_UNIT.get(column, 0) for column, delta in deltas.items()))


def effort_from_cost(cost: Mapping[str, int]) -> int:
    """Total materials spent, 2 points per unit."""
    return clamp(2 * sum(cost.values()))


def score(factors: Mapping[str, int]) -> int:
    """Weighted sum of the six factors. Missing factors count as 0."""
    return clamp(sum(WEIGHTS[name] * factors.get(name, 0) for name in WEIGHTS))
