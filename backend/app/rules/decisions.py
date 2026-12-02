"""The Water Decision: the colony votes on its water policy.

Stage 0 design:
  industrial -> unlocks the Pump House (fast growth, falling river health)
  conserve   -> unlocks Filtration-related building (slow growth, healthy river)
  share      -> rationing: water demand falls by 20%
  A tie goes to Conserve.

A later Charter can hold its own vote and overturn the earlier result.
When it does, the earlier decision's colony effects are reversed and its
unlock is replaced.
"""
from collections import Counter
from collections.abc import Iterable, Mapping

from app.rules.errors import RuleViolation

WATER_POLICY = "water_policy"
DECISIONS: dict[str, tuple[str, ...]] = {
    WATER_POLICY: ("industrial", "conserve", "share"),
}
OPTION_NAMES = {"industrial": "Industrial", "conserve": "Conserve", "share": "Share"}
TIE_WINNER = "conserve"
UNLOCK_PREFIX = "decision:"
SHARE_DEMAND_CUT_PERCENT = 20


def validate_vote(decision_key: str, option: str) -> None:
    options = DECISIONS.get(decision_key)
    if options is None:
        raise RuleViolation("unknown_decision", f"There is no decision called '{decision_key}'.",
                            {"valid_decisions": sorted(DECISIONS)})
    if option not in options:
        raise RuleViolation("invalid_option", f"'{option}' is not an option for this decision.",
                            {"valid_options": list(options)})


def tally(decision_key: str, votes: Iterable[str]) -> tuple[str, dict[str, int]]:
    """Count votes. Returns (winner, counts). A tie goes to Conserve."""
    options = DECISIONS[decision_key]
    counts = {option: 0 for option in options}
    counts.update(Counter(votes))
    if sum(counts.values()) == 0:
        raise RuleViolation("no_votes", "Nobody has voted yet.")

    top = max(counts.values())
    leaders = [option for option, n in counts.items() if n == top]
    winner = leaders[0] if len(leaders) == 1 else TIE_WINNER
    return winner, counts


def decision_effects(option: str, colony: Mapping[str, int]) -> dict[str, int]:
    """Colony changes applied when an option wins."""
    if option == "share":
        return {"water_demand": -(colony["water_demand"] * SHARE_DEMAND_CUT_PERCENT // 100)}
    return {}


def reverse(effects: Mapping[str, int]) -> dict[str, int]:
    return {column: -delta for column, delta in effects.items()}


def replace_unlocks(unlocks: Iterable[str], option: str) -> list[str]:
    """Drop any earlier decision unlock, add the new one."""
    kept = [u for u in unlocks if not u.startswith(UNLOCK_PREFIX)]
    return [*kept, f"{UNLOCK_PREFIX}{option}"]


def describe(
    *, charter_number: int, winner: str, counts: Mapping[str, int], previous: str | None
) -> tuple[str, str]:
    """Title and summary for the decision's Memory Seed."""
    name = OPTION_NAMES[winner]
    total = sum(counts.values())
    if previous and previous != winner:
        title = f"The colony overturned {OPTION_NAMES[previous]} for {name}"
    elif previous == winner:
        title = f"The colony reaffirmed {name}"
    else:
        title = f"The colony chose {name}"

    tally_text = ", ".join(f"{OPTION_NAMES[o]} {n}" for o, n in counts.items())
    tie_note = " The vote was tied, so Conserve won." if list(counts.values()).count(counts[winner]) > 1 else ""
    summary = (
        f"In Charter {charter_number}, the settlers voted on the colony's water policy "
        f"({total} vote{'s' if total != 1 else ''}: {tally_text}). {name} won.{tie_note}"
    )
    return title, summary
