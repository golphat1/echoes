"""The Witness: watches accepted events and records Memory Seeds.

In the story, the Witness is the one part of ORIGIN still running. It records
but never predicts. In code it is a thin service:

  1. gather facts the pure rules need (first of its type? seeds already present?)
  2. call rules.memory.detect() and rules.memory.select_seeds()
  3. insert MemorySeed rows and MemoryLink rows

It runs INSIDE the command's transaction. If anything fails, the event, its
effects and its memories are all rolled back together, so history can never
disagree with the world.
"""
import uuid
from collections.abc import Mapping, Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Character, Charter, Colony, MemoryLink, MemorySeed, Structure, WorldEvent
from app.rules.memory import SNAPSHOT_FIELDS, Facts, detect, select_seeds
from app.rules.significance import score
from app.rules.simulation import TurningPoint


def snapshot(colony: Colony) -> dict[str, int | str]:
    """Copy the colony values the Witness compares before/after an event."""
    return {name: getattr(colony, name) for name in SNAPSHOT_FIELDS}


def observe(
    db: Session,
    *,
    event: WorldEvent,
    character: Character,
    charter: Charter,
    colony: Colony,
    before: Mapping[str, int | str],
) -> list[MemorySeed]:
    facts = _gather_facts(db, event, colony)

    candidates = detect(
        command_type=event.command_type,
        effects=event.effects,
        before=before,
        after=snapshot(colony),
        actor_name=character.name,
        day=event.day,
        facts=facts,
    )
    kept = select_seeds(candidates)
    if not kept:
        return []

    # A completed community project credits every contributor; otherwise the actor.
    participants = event.effects.get("contributor_ids") or [str(character.id)]
    structure_id = _subject_structure_id(event.effects)

    seeds_by_key: dict[str, MemorySeed] = {}
    for candidate, significance in kept:
        seed = MemorySeed(
            colony_id=colony.id,
            charter_id=charter.id,
            source_event_id=event.id,
            seed_type=candidate.seed_type,
            category=candidate.category,
            title=candidate.title,
            summary=candidate.summary,
            significance=significance,
            factors=dict(candidate.factors),
            participants=list(participants),
            day=event.day,
            # The "structure" candidate is about a specific structure (Stage 4).
            structure_id=structure_id if candidate.key == "structure" else None,
        )
        db.add(seed)
        seeds_by_key[candidate.key] = seed
    db.flush()  # assigns seed ids, needed for the links

    for candidate, _ in kept:
        for cause_key, link_type in candidate.caused_by:
            cause = seeds_by_key.get(cause_key)
            if cause is not None:
                db.add(MemoryLink(
                    from_seed_id=cause.id,
                    to_seed_id=seeds_by_key[candidate.key].id,
                    link_type=link_type,
                ))
        # Links from seeds already in the archive to this new seed (Stage 4),
        # e.g. "A Well stopped working" --repaired--> "The Well restored".
        for existing_id, link_type in candidate.links_to_existing:
            db.add(MemoryLink(
                from_seed_id=uuid.UUID(existing_id),
                to_seed_id=seeds_by_key[candidate.key].id,
                link_type=link_type,
            ))
    db.flush()

    return list(seeds_by_key.values())


def _subject_structure_id(effects: Mapping) -> uuid.UUID | None:
    raw = effects.get("structure", {}).get("id") or effects.get("repair", {}).get("structure_id")
    return uuid.UUID(raw) if raw else None


def _gather_facts(db: Session, event: WorldEvent, colony: Colony) -> Facts:
    first_of_type = False
    structure_type = event.effects.get("structure", {}).get("type")
    if structure_type:
        # The new structure is already flushed, so "first" means a count of exactly 1.
        count = db.scalar(
            select(func.count())
            .select_from(Structure)
            .where(Structure.colony_id == colony.id, Structure.structure_type == structure_type)
        )
        first_of_type = count == 1

    prior_seed_types = frozenset(
        db.scalars(select(MemorySeed.seed_type).where(MemorySeed.colony_id == colony.id).distinct()).all()
    )

    # Stage 4: a repair links back to the memory of the structure failing.
    failure_seed_id = None
    repaired_id = event.effects.get("repair", {}).get("structure_id")
    if repaired_id:
        failure = db.scalar(
            select(MemorySeed)
            .where(MemorySeed.seed_type == "structure_failed", MemorySeed.structure_id == uuid.UUID(repaired_id))
            .order_by(MemorySeed.created_at.desc())
            .limit(1)
        )
        failure_seed_id = str(failure.id) if failure else None

    return Facts(first_of_type=first_of_type, prior_seed_types=prior_seed_types, failure_seed_id=failure_seed_id)


# --------------------------------------------------------------------------- #
# Stage 5: turning points caused by time passing, not by a player
# --------------------------------------------------------------------------- #

TURNING_POINT_FACTORS = {"impact": 80, "novelty": 70, "consequence": 90,
                         "effort": 0, "participation": 0, "duration": 70}


def record_turning_points(
    db: Session,
    *,
    colony: Colony,
    charter: Charter,
    day: int,
    points: Sequence[TurningPoint],
) -> list[MemorySeed]:
    """Save each turning point of a simulated day as a Memory Seed.

    Turning points are always remembered: they are rare by construction
    (a threshold crossed, a store emptied, a stage gained or lost).
    If the rules name structure types that caused it (the Pump House for a
    declining river), the newest memory of such a structure is linked as the cause.
    """
    seeds = []
    for point in points:
        seed = MemorySeed(
            colony_id=colony.id,
            charter_id=charter.id,
            source_event_id=None,  # time did this, not a player
            seed_type=point.seed_type,
            category=point.category,
            title=point.title,
            summary=point.summary,
            significance=score(TURNING_POINT_FACTORS),
            factors=dict(TURNING_POINT_FACTORS),
            participants=[],
            day=day,
        )
        db.add(seed)
        db.flush()

        if point.cause_structure_types:
            cause = db.scalar(
                select(MemorySeed)
                .join(Structure, MemorySeed.structure_id == Structure.id)
                .where(
                    MemorySeed.colony_id == colony.id,
                    Structure.structure_type.in_(point.cause_structure_types),
                )
                .order_by(MemorySeed.created_at.desc())
                .limit(1)
            )
            if cause is not None:
                db.add(MemoryLink(from_seed_id=cause.id, to_seed_id=seed.id, link_type=point.link_type))
        seeds.append(seed)
    db.flush()
    return seeds
