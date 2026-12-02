"""Closing a vote and putting its result into effect.

close_decision() runs as ONE transaction:
  1. Lock the Charter (must be open) and the colony.
  2. Count the votes (pure rules; a tie goes to Conserve).
  3. Find the colony's previous decision of the same kind, from an earlier Charter.
  4. Overturned? Reverse the previous decision's colony effects, then apply
     the new ones. Reaffirmed? Keep the previous effects in force.
  5. Replace the Charter's decision unlock (e.g. decision:industrial).
  6. Record a Memory Seed for the decision.
  7. Commit.

There is no login yet, so the playtest facilitator closes votes.
"""
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Charter, Colony, Decision, MemorySeed, Vote
from app.models.base import utc_now
from app.rules import decisions as rules
from app.rules.errors import RuleViolation
from app.rules.significance import score


@dataclass
class CloseOutcome:
    decision: Decision
    seed: MemorySeed
    previous_result: str | None


def close_decision(db: Session, charter_id: uuid.UUID, decision_key: str) -> CloseOutcome:
    try:
        outcome = _close(db, charter_id, decision_key)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return outcome


def _close(db: Session, charter_id: uuid.UUID, decision_key: str) -> CloseOutcome:
    charter = db.scalar(select(Charter).where(Charter.id == charter_id).with_for_update())
    if charter is None:
        raise RuleViolation("charter_not_found", "That Charter does not exist.", http_status=404)
    if charter.status != "open":
        raise RuleViolation("charter_sealed", "This Charter is sealed.", http_status=409)
    colony = db.scalar(select(Colony).where(Colony.id == charter.colony_id).with_for_update())

    decision = db.scalar(
        select(Decision)
        .where(Decision.charter_id == charter.id, Decision.decision_key == decision_key)
        .with_for_update()
    )
    if decision is None:
        raise RuleViolation("decision_not_found", "Nobody has voted on this in this Charter yet.", http_status=404)
    if decision.status != "open":
        raise RuleViolation("decision_closed", "This vote has already closed.", http_status=409)

    votes = db.scalars(select(Vote).where(Vote.decision_id == decision.id)).all()
    winner, counts = rules.tally(decision_key, [v.option for v in votes])

    previous = db.scalar(
        select(Decision)
        .join(Charter, Decision.charter_id == Charter.id)
        .where(
            Charter.colony_id == colony.id,
            Charter.number < charter.number,
            Decision.decision_key == decision_key,
            Decision.status == "closed",
        )
        .order_by(Charter.number.desc())
        .limit(1)
    )

    if previous is not None and previous.result == winner:
        # Reaffirmed: the earlier effects stay in force. Carry them forward so a
        # future overturn can still reverse them.
        applied = dict(previous.applied_effects)
    else:
        if previous is not None:
            for column, delta in rules.reverse(previous.applied_effects).items():
                setattr(colony, column, getattr(colony, column) + delta)
        applied = rules.decision_effects(winner, {"water_demand": colony.water_demand})
        for column, delta in applied.items():
            setattr(colony, column, getattr(colony, column) + delta)

    charter.unlocks = rules.replace_unlocks(charter.unlocks, winner)

    decision.status = "closed"
    decision.result = winner
    decision.counts = counts
    decision.applied_effects = applied
    decision.closed_at = utc_now()

    title, summary = rules.describe(
        charter_number=charter.number,
        winner=winner,
        counts=counts,
        previous=previous.result if previous else None,
    )
    voters = sorted({str(v.character_id) for v in votes})
    factors = {
        "impact": 60,
        "novelty": 100 if previous is None else 60,
        "consequence": 80,
        "effort": 20,
        "participation": min(100, 20 * len(voters)),
        "duration": 80,
    }
    seed = MemorySeed(
        colony_id=colony.id,
        charter_id=charter.id,
        source_event_id=None,  # a vote result, not a single player's action
        seed_type="decision_made",
        category="social",
        title=title,
        summary=summary,
        significance=score(factors),
        factors=factors,
        participants=voters,
        day=colony.day,
    )
    db.add(seed)
    db.flush()
    return CloseOutcome(decision=decision, seed=seed, previous_result=previous.result if previous else None)
