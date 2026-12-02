"""Legacy titles: cosmetic recognition earned across Charters.

Stage 0 rule: the Legacy record unlocks cosmetic titles and extra choices
only, never power. Titles are computed from verified history every time
they're requested, so they can't drift out of sync with the archive.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class LegacyStats:
    characters: int
    founded: bool               # had a character in Charter 1 who appears in a memory
    heirs: int                  # characters with an ancestor
    memories: int               # distinct memories any of the account's characters appear in
    structures_built: int       # solo builds plus completing contributions
    restorations: int           # "The X restored" memories
    votes: int
    completed_projects: int     # completed projects the account contributed to


# (title, description, rule). Order is the display order.
TITLES = (
    ("Founder", "Remembered in a colony's first Charter", lambda s: s.founded),
    ("Heir", "Continued a family line into a later Charter", lambda s: s.heirs > 0),
    ("Builder", "Built three or more structures", lambda s: s.structures_built >= 3),
    ("Many Hands", "Helped complete a community project", lambda s: s.completed_projects > 0),
    ("Restorer", "Brought a failed structure back into service", lambda s: s.restorations > 0),
    ("Voice of the Colony", "Voted on a colony decision", lambda s: s.votes > 0),
    ("Witnessed", "Appears in five or more memories", lambda s: s.memories >= 5),
)


def earned_titles(stats: LegacyStats) -> list[dict[str, str]]:
    return [{"title": t, "description": d} for t, d, rule in TITLES if rule(stats)]
