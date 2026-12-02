"""Advancing time: run the daily simulation for a colony.

advance_days() runs as ONE transaction, however many days are requested:
  for each day:
    1. read the colony into a ColonyDay
    2. rules.simulation.simulate_day()        (pure)
    3. write the new values back
    4. the Witness records any turning points
    5. inherited missions are checked
  commit

Time only passes in a colony with an open Charter: a sealed world is frozen.
There is no login or clock yet, so the facilitator advances days (in Stage 0
terms, one day = 5 real minutes of play). A scheduler can call the same
service later.
"""
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Charter, Colony, MemorySeed, Mission
from app.rules.errors import RuleViolation
from app.rules.simulation import ColonyDay, simulate_day
from app.services import mission_service, witness

MAX_DAYS_PER_CALL = 30
COLONY_DAY_FIELDS = tuple(ColonyDay.__dataclass_fields__)


@dataclass
class DayRecord:
    day: int
    water_shortfall: int
    food_grown: int
    hungry: bool
    memories: list[MemorySeed] = field(default_factory=list)
    missions_completed: list[Mission] = field(default_factory=list)


@dataclass
class AdvanceOutcome:
    colony: Colony
    days: list[DayRecord]


def advance_days(db: Session, colony_id: uuid.UUID, days: int) -> AdvanceOutcome:
    if not 1 <= days <= MAX_DAYS_PER_CALL:
        raise RuleViolation("invalid_days", f"Advance between 1 and {MAX_DAYS_PER_CALL} days at a time.")
    try:
        outcome = _advance(db, colony_id, days)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return outcome


def _advance(db: Session, colony_id: uuid.UUID, days: int) -> AdvanceOutcome:
    colony = db.scalar(select(Colony).where(Colony.id == colony_id).with_for_update())
    if colony is None:
        raise RuleViolation("colony_not_found", "That colony does not exist.", http_status=404)

    charter = db.scalar(
        select(Charter).where(Charter.colony_id == colony.id, Charter.status == "open").with_for_update()
    )
    if charter is None:
        raise RuleViolation("no_open_charter", "Time only passes in a colony with an open Charter.", http_status=409)

    records = []
    for _ in range(days):
        state = ColonyDay(**{name: getattr(colony, name) for name in COLONY_DAY_FIELDS})
        result = simulate_day(state)

        for name in COLONY_DAY_FIELDS:
            setattr(colony, name, getattr(result.state, name))

        memories = witness.record_turning_points(
            db, colony=colony, charter=charter, day=state.day, points=result.turning_points
        )
        completed = mission_service.check_missions(db, charter=charter, colony=colony)
        records.append(DayRecord(
            day=state.day,
            water_shortfall=result.water_shortfall,
            food_grown=result.food_grown,
            hungry=result.hungry,
            memories=memories,
            missions_completed=completed,
        ))

    db.flush()
    return AdvanceOutcome(colony=colony, days=records)
