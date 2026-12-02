"""Playtest metrics. Pure functions only.

The Stage 0 experiment asks: do players who inherit a world shaped by real
previous players actually ENGAGE with that inheritance?

Inherited World Engagement Rate (IWER), as defined in Stage 0:

    IWER = players who engaged with inherited conditions
           ------------------------------------------------ x 100
           players exposed to inherited conditions

"Exposed": every settler in Charter 2 or later (Charter 1 inherits nothing).

"Engaged": at least one ACTIVE interaction with what earlier Charters left:
  repaired_inherited           repaired a structure built in an earlier Charter
  continued_inherited_project  contributed to a project started in an earlier Charter
  completed_inherited_mission  completed a mission handed down at the seal
  viewed_inherited_memory      opened an earlier Charter's memory in the archive
  followed_history_link        followed a cause/effect link in the archive

Merely being SHOWN the inheritance (MARA's intro) is exposure, not engagement,
so `inheritance_viewed` is counted separately and never raises IWER.
"""
from collections.abc import Iterable, Mapping

ENGAGEMENT_REASONS: tuple[str, ...] = (
    "repaired_inherited",
    "continued_inherited_project",
    "completed_inherited_mission",
    "viewed_inherited_memory",
    "followed_history_link",
)

# Event types a client may report. Anything else is rejected.
TELEMETRY_EVENTS: tuple[str, ...] = (
    "game_opened",
    "intro_viewed",
    "inheritance_viewed",
    "tab_viewed",
    "archive_opened",
    "memory_viewed",
    "link_followed",
)


def iwer(exposed: int, engaged: int) -> float | None:
    """Percentage, one decimal. None when nobody was exposed (e.g. Charter 1)."""
    if exposed <= 0:
        return None
    return round(100 * engaged / exposed, 1)


def summarise_engagement(
    reasons_by_character: Mapping[str, Iterable[str]], exposed_ids: Iterable[str]
) -> dict:
    """Combine per-character reasons into the numbers a facilitator reads."""
    exposed = list(exposed_ids)
    by_reason = {reason: 0 for reason in ENGAGEMENT_REASONS}
    engaged = 0
    for character_id in exposed:
        reasons = set(reasons_by_character.get(character_id, ()))
        if reasons:
            engaged += 1
        for reason in reasons:
            if reason in by_reason:
                by_reason[reason] += 1
    return {
        "exposed": len(exposed),
        "engaged": engaged,
        "iwer": iwer(len(exposed), engaged),
        "by_reason": by_reason,
    }
