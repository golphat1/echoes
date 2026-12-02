"""Sealing a Charter and handing the world to the next one.

seal_charter() runs as ONE transaction, in this order:

  1. Lock the Charter (must be open) and its colony.
  2. Snapshot the world exactly as the cohort left it.
  3. Record a seal-time Memory Seed: "The end of Charter N".
  4. Mark the Charter sealed. Its characters can no longer act.
  5. Open the next Charter, carrying over unlocks (decisions stay binding).
  6. Decay every structure to 90%. Structures that fall below 50% stop
     working and their effects are removed from the colony.
  7. Write InheritedConditions explaining all this to the new cohort.
     Stage 4 adds: "stopped working" memories, unfinished projects (carried
     over; 25%+ funded ones become memories), expired votes, and inherited
     missions for the next cohort.
  8. Commit.

If any step fails, nothing happens: the Charter stays open and the world
is unchanged.
"""
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Character,
    Charter,
    CharterSnapshot,
    Colony,
    Decision,
    InheritedCondition,
    MemorySeed,
    Mission,
    Project,
    Structure,
    WorldEvent,
)
from app.models.base import utc_now
from app.rules.errors import RuleViolation
from app.rules.inheritance import (
    StructureChange,
    UnfinishedProject,
    decay,
    describe_failure,
    describe_unfinished,
    effects_lost,
    plan_conditions,
    summarise_charter,
)
from app.rules.missions import FailedStructure, OpenProject, plan_missions
from app.rules.projects import ABANDON_SEED_THRESHOLD
from app.rules.projects import progress as project_progress
from app.rules.significance import score
from app.services.mission_service import create_missions
from app.services.society_actions import project_contributor_ids, project_totals
from app.services.witness import snapshot as colony_snapshot

# Every colony column worth recording in a snapshot (Witness fields + day and food stock).
SNAPSHOT_COLUMNS = ("day", "food_stock", "water_secure_days")

WATER_SEED_TYPES = ("water_balance_reached", "water_balance_lost")


@dataclass
class SealOutcome:
    sealed: Charter
    snapshot: CharterSnapshot
    seal_seed: MemorySeed
    next_charter: Charter
    conditions: list[InheritedCondition]
    missions: list[Mission]


def seal_charter(db: Session, charter_id: uuid.UUID) -> SealOutcome:
    try:
        outcome = _seal(db, charter_id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return outcome


def _seal(db: Session, charter_id: uuid.UUID) -> SealOutcome:
    # --- 1. lock ---
    charter = db.scalar(select(Charter).where(Charter.id == charter_id).with_for_update())
    if charter is None:
        raise RuleViolation("charter_not_found", "That Charter does not exist.", http_status=404)
    if charter.status != "open":
        raise RuleViolation("charter_sealed", "This Charter is already sealed.", http_status=409)
    colony = db.scalar(select(Colony).where(Colony.id == charter.colony_id).with_for_update())

    structures = db.scalars(
        select(Structure).where(Structure.colony_id == colony.id).order_by(Structure.created_at).with_for_update()
    ).all()
    settlers = db.scalars(select(Character).where(Character.charter_id == charter.id)).all()
    charter_seeds = db.scalars(select(MemorySeed).where(MemorySeed.charter_id == charter.id)).all()

    # --- 2. snapshot (before any decay) ---
    state = {**colony_snapshot(colony), **{c: getattr(colony, c) for c in SNAPSHOT_COLUMNS}}
    snap = CharterSnapshot(
        charter_id=charter.id,
        colony_id=colony.id,
        colony_state=state,
        structures=[
            {"id": str(s.id), "type": s.structure_type, "condition": s.condition, "charter_id": str(s.charter_id)}
            for s in structures
        ],
        settler_count=len(settlers),
        seed_count=len(charter_seeds),
    )
    db.add(snap)

    # --- 3. seal-time Memory Seed (no source event: that's why the column is nullable) ---
    built_here = [s.structure_type for s in structures if s.charter_id == charter.id]
    title, summary = summarise_charter(
        number=charter.number, day=colony.day, settler_count=len(settlers),
        built_types=built_here, colony=state,
    )
    seal_seed = MemorySeed(
        colony_id=colony.id,
        charter_id=charter.id,
        source_event_id=None,
        seed_type="charter_sealed",
        category="historical",
        title=title,
        summary=summary,
        significance=100,  # the end of an era is always significant
        factors={"impact": 100, "novelty": 100, "consequence": 100,
                 "effort": 100, "participation": 100, "duration": 100},
        participants=[str(c.id) for c in settlers],
        day=colony.day,
    )
    db.add(seal_seed)

    # --- 4. seal ---
    charter.status = "sealed"
    charter.sealed_at = utc_now()

    # --- 5. next Charter ---
    next_charter = Charter(
        colony_id=colony.id,
        number=charter.number + 1,
        unlocks=list(charter.unlocks),  # decisions stay binding
    )
    db.add(next_charter)
    db.flush()  # ids for seal_seed and next_charter

    # --- 6. decay ---
    changes: list[StructureChange] = []
    for structure in structures:
        change = StructureChange(
            structure.structure_type, structure.condition, decay(structure.condition), str(structure.id)
        )
        structure.condition = change.condition_after
        changes.append(change)

    for column, delta in effects_lost(changes).items():
        setattr(colony, column, getattr(colony, column) + delta)

    # --- 6b. Stage 4: a memory for each structure that just stopped working ---
    for change in changes:
        if change.newly_failed:
            title, summary = describe_failure(change.structure_type, charter.number, change.condition_after)
            db.add(_seal_time_seed(
                colony, charter, "structure_failed", "environmental", title, summary,
                participants=[], structure_id=uuid.UUID(change.structure_id),
            ))

    # --- 6c. Stage 4: unfinished community projects carry over ---
    unfinished = _unfinished_projects(db, colony, charter)

    # --- 6d. Stage 4: votes still open in the sealed Charter expire ---
    for decision in db.scalars(
        select(Decision).where(Decision.charter_id == charter.id, Decision.status == "open")
    ).all():
        decision.status = "expired"

    # --- 7. inherited conditions ---
    first_seed_by_type = _first_seed_by_type(db, colony.id)
    latest_water_seed = db.scalar(
        select(MemorySeed)
        .where(MemorySeed.colony_id == colony.id, MemorySeed.seed_type.in_(WATER_SEED_TYPES))
        .order_by(MemorySeed.created_at.desc())
        .limit(1)
    )

    plans = plan_conditions(
        from_charter_number=charter.number,
        colony=colony_snapshot(colony),  # values after decay
        changes=changes,
        first_seed_by_type=first_seed_by_type,
        latest_water_seed_id=str(latest_water_seed.id) if latest_water_seed else None,
        projects=unfinished,
    )
    conditions = [
        InheritedCondition(
            charter_id=next_charter.id,
            from_charter_id=charter.id,
            condition_type=plan.condition_type,
            title=plan.title,
            description=plan.description,
            data=plan.data,
            source_seed_id=uuid.UUID(plan.source_seed_id) if plan.source_seed_id else None,
        )
        for plan in plans
    ]
    db.add_all(conditions)
    db.flush()

    # --- 7b. Stage 4: inherited missions for the next cohort ---
    mission_plans = plan_missions(
        from_charter_number=charter.number,
        colony=colony_snapshot(colony),
        failed=[FailedStructure(c.structure_id, c.structure_type) for c in changes if not c.working],
        projects=[OpenProject(p.project_id, p.structure_type, p.progress) for p in unfinished],
    )
    missions = create_missions(db, next_charter, mission_plans)

    return SealOutcome(charter, snap, seal_seed, next_charter, conditions, missions)


def _seal_time_seed(
    colony: Colony,
    charter: Charter,
    seed_type: str,
    category: str,
    title: str,
    summary: str,
    *,
    participants: list[str],
    structure_id: uuid.UUID | None = None,
) -> MemorySeed:
    """A Memory Seed created by sealing, not by a player action (no source event)."""
    factors = {"impact": 70, "novelty": 60, "consequence": 80, "effort": 0,
               "participation": min(100, 20 * len(participants)), "duration": 80}
    return MemorySeed(
        colony_id=colony.id,
        charter_id=charter.id,
        source_event_id=None,
        structure_id=structure_id,
        seed_type=seed_type,
        category=category,
        title=title,
        summary=summary,
        significance=score(factors),
        factors=factors,
        participants=participants,
        day=colony.day,
    )


def _unfinished_projects(db: Session, colony: Colony, charter: Charter) -> list[UnfinishedProject]:
    """Active projects carry over. Those at least 25% funded become Memory Seeds."""
    result: list[UnfinishedProject] = []
    projects = db.scalars(
        select(Project).where(Project.colony_id == colony.id, Project.status == "active").order_by(Project.created_at)
    ).all()
    for project in projects:
        pct = project_progress(project.cost, project_totals(db, project.id))
        seed_id = None
        if pct >= ABANDON_SEED_THRESHOLD:
            title, summary = describe_unfinished(project.structure_type, charter.number, pct)
            seed = _seal_time_seed(
                colony, charter, "project_abandoned", "construction", title, summary,
                participants=project_contributor_ids(db, project.id),
            )
            db.add(seed)
            db.flush()
            seed_id = str(seed.id)
        result.append(UnfinishedProject(str(project.id), project.structure_type, pct, seed_id))
    return result


def _first_seed_by_type(db: Session, colony_id: uuid.UUID) -> dict[str, str]:
    """structure_type -> id of its 'The first X' seed, read from the event effects."""
    seeds = db.scalars(
        select(MemorySeed).where(MemorySeed.colony_id == colony_id, MemorySeed.seed_type == "structure_first")
    ).all()
    result: dict[str, str] = {}
    for seed in seeds:
        if seed.source_event_id is None:
            continue
        event = db.get(WorldEvent, seed.source_event_id)
        structure_type = event.effects.get("structure", {}).get("type") if event else None
        if structure_type:
            result.setdefault(structure_type, str(seed.id))
    return result


def current_charter(db: Session, colony_id: uuid.UUID) -> Charter | None:
    """The colony's open Charter, if any."""
    return db.scalar(
        select(Charter).where(Charter.colony_id == colony_id, Charter.status == "open")
        .order_by(Charter.number.desc()).limit(1)
    )
