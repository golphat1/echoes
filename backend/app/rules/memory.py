"""Memory triggers: which world events become Memory Seeds.

Pure functions only. The Witness service (app/services/witness.py) gathers
the facts from the database, calls these functions, then saves the result.

Two steps:
  1. detect()       -> a list of SeedCandidates for one event
  2. select_seeds() -> which candidates are kept, with their scores

A candidate is kept when:
  - it is marked `always` (milestones such as "first Well"), or
  - its significance score >= SEED_THRESHOLD, or
  - a kept candidate names it as a cause. A remembered effect always keeps
    its cause, so history never says "this happened" without "because of that".
"""
from collections.abc import Mapping
from dataclasses import dataclass, field

from app.rules.significance import SEED_THRESHOLD, effort_from_cost, impact_from_deltas, score
from app.rules.structures import STRUCTURES

# Colony values the Witness compares before and after each event.
SNAPSHOT_FIELDS: tuple[str, ...] = (
    "stage",
    "water_supply",
    "water_demand",
    "water_storage",
    "food_production",
    "river_health",
    "river_health_drift",
    "food_stock",      # Stage 5
    "water_stored",    # Stage 5
)

LABELS: dict[str, str] = {
    "water_supply": "water supply",
    "water_demand": "water demand",
    "water_storage": "water storage",
    "food_production": "food production",
    "river_health": "river health",
    "river_health_drift": "river health trend",
}


@dataclass(frozen=True)
class Facts:
    """Things the pure rules cannot know without the database."""

    first_of_type: bool = False           # is this the colony's first structure of its type?
    prior_seed_types: frozenset[str] = frozenset()  # seed types this colony already has
    failure_seed_id: str | None = None    # Stage 4: the "stopped working" seed of a repaired structure


@dataclass(frozen=True)
class SeedCandidate:
    key: str                  # unique within one event, used to link candidates
    seed_type: str            # e.g. "structure_first", "water_balance_reached"
    category: str             # Stage 0 categories: construction, environmental, ...
    title: str
    summary: str
    factors: dict[str, int]
    always: bool = False
    # (cause_key, link_type): which other candidate in this batch caused this one.
    caused_by: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    # (existing_seed_id, link_type): links FROM a seed already in the archive
    # TO this new seed, e.g. "A Well stopped working" --repaired--> "The Well restored".
    # Direction is always cause -> effect, so the failure shows up as the repair's cause.
    links_to_existing: tuple[tuple[str, str], ...] = field(default_factory=tuple)


# --------------------------------------------------------------------------- #
# Step 1: detect candidates
# --------------------------------------------------------------------------- #


def detect(
    *,
    command_type: str,
    effects: Mapping,
    before: Mapping[str, int | str],
    after: Mapping[str, int | str],
    actor_name: str,
    day: int,
    facts: Facts,
) -> list[SeedCandidate]:
    """Return the memory candidates one accepted event produces.

    Gathering, voting, starting a project and partial contributions change no
    shared colony value, so they produce no candidates. Only shared-world
    changes are history. (Decisions get their own seed when the vote closes.)

    Events that DO produce candidates:
      build                       -> a new structure
      contribute (that completes) -> a new structure, built by many hands
      repair                      -> a structure restored
    """
    if command_type == "repair":
        return _repair_candidates(effects, before, after, actor_name, day, facts)
    if "structure" not in effects:
        return []

    structure_type = effects["structure"]["type"]
    spec = STRUCTURES[structure_type]
    # Completed projects record their full cost; solo builds derive it from inventory.
    cost = effects.get("cost") or {resource: -delta for resource, delta in effects.get("inventory", {}).items()}
    deltas = dict(effects.get("colony", {}))
    builders = len(effects.get("contributor_ids", [])) or 1

    candidates: list[SeedCandidate] = []
    balance = _water_balance_candidate(before, after, day, facts)

    # --- the structure itself ---
    factors = {
        "impact": impact_from_deltas(deltas),
        "novelty": 100 if facts.first_of_type else 10,
        "consequence": 100 if balance else 30,
        "effort": effort_from_cost(cost),
        "participation": min(100, 20 * builders),  # 20 per contributor
        "duration": 80,       # structures outlive the Charter
    }
    if builders > 1:
        who, verb = f"{builders} settlers", "completed"
        together = " together"
    else:
        who, verb, together = actor_name, "built", ""

    if facts.first_of_type:
        title = f"The first {spec.name}"
        opening = f"{who} {verb} the colony's first {spec.name}{together} on day {day}."
    else:
        title = f"Another {spec.name}"
        opening = f"{who} {verb} another {spec.name}{together} on day {day}."

    candidates.append(
        SeedCandidate(
            key="structure",
            seed_type="structure_first" if facts.first_of_type else "structure_built",
            category="construction",
            title=title,
            summary=" ".join([opening, *_describe_changes(before, after, deltas)]),
            factors=factors,
            always=facts.first_of_type,
        )
    )

    if balance:
        candidates.append(balance)

    return candidates


def _repair_candidates(effects, before, after, actor_name, day, facts) -> list[SeedCandidate]:
    """A repair matters when it brings a failed structure back into service."""
    repair = effects["repair"]
    spec = STRUCTURES[repair["type"]]
    was_failed = repair["condition_before"] < 50
    deltas = dict(effects.get("colony", {}))  # effects restored, if it had failed
    cost = {resource: -delta for resource, delta in effects.get("inventory", {}).items()}
    balance = _water_balance_candidate(before, after, day, facts)

    if was_failed:
        title = f"The {spec.name} restored"
        opening = f"{actor_name} repaired a {spec.name} that had stopped working, on day {day}."
    else:
        title = f"A {spec.name} maintained"
        opening = (f"{actor_name} repaired a worn {spec.name} "
                   f"({repair['condition_before']}% to 100%) on day {day}.")

    links = ()
    if was_failed and facts.failure_seed_id:
        links = ((facts.failure_seed_id, "repaired"),)

    candidates = [SeedCandidate(
        key="structure",  # same key as builds, so a balance crossing links to it
        seed_type="structure_repaired",
        category="construction",
        title=title,
        summary=" ".join([opening, *_describe_changes(before, after, deltas)]),
        factors={
            "impact": impact_from_deltas(deltas),
            "novelty": 40,
            "consequence": 100 if balance else (60 if was_failed else 10),
            "effort": effort_from_cost(cost),
            "participation": 20,
            "duration": 60,
        },
        always=was_failed,
        links_to_existing=links,
    )]
    if balance:
        candidates.append(balance)
    return candidates


def _water_balance_candidate(before, after, day, facts) -> SeedCandidate | None:
    """Detect the colony crossing the line between enough water and too little."""
    was_ok = before["water_supply"] >= before["water_demand"]
    is_ok = after["water_supply"] >= after["water_demand"]
    if was_ok == is_ok:
        return None

    supply, demand = after["water_supply"], after["water_demand"]

    if is_ok:
        first_time = "water_balance_reached" not in facts.prior_seed_types
        return SeedCandidate(
            key="water_balance",
            seed_type="water_balance_reached",
            category="environmental",
            title="Water supply met demand" + (" for the first time" if first_time else " again"),
            summary=f"On day {day}, the colony's water supply ({supply}) reached its demand ({demand}).",
            factors={"impact": 70, "novelty": 100 if first_time else 40, "consequence": 100,
                     "effort": 0, "participation": 20, "duration": 60},
            always=True,
            caused_by=(("structure", "caused"),),
        )

    return SeedCandidate(
        key="water_balance",
        seed_type="water_balance_lost",
        category="environmental",
        title="Water demand outgrew supply",
        summary=f"On day {day}, water demand ({demand}) rose above supply ({supply}).",
        factors={"impact": 70, "novelty": 60, "consequence": 100,
                 "effort": 0, "participation": 20, "duration": 60},
        always=True,
        caused_by=(("structure", "worsened"),),
    )


def _describe_changes(before, after, deltas) -> list[str]:
    """Plain-language sentences for each colony value an event changed."""
    sentences = []
    for column in deltas:
        label = LABELS.get(column, column)
        sentences.append(f"{label.capitalize()} went from {before[column]} to {after[column]}.")
    return sentences


# --------------------------------------------------------------------------- #
# Step 2: select which candidates become seeds
# --------------------------------------------------------------------------- #


def select_seeds(candidates: list[SeedCandidate]) -> list[tuple[SeedCandidate, int]]:
    """Return kept candidates with their significance, in original order."""
    scores = {c.key: score(c.factors) for c in candidates}
    by_key = {c.key: c for c in candidates}

    kept = {c.key for c in candidates if c.always or scores[c.key] >= SEED_THRESHOLD}

    # A kept effect keeps its cause. Repeat until nothing new is added,
    # so chains (A caused B caused C) are kept whole.
    changed = True
    while changed:
        changed = False
        for key in list(kept):
            for cause_key, _ in by_key[key].caused_by:
                if cause_key in by_key and cause_key not in kept:
                    kept.add(cause_key)
                    changed = True

    return [(c, scores[c.key]) for c in candidates if c.key in kept]
