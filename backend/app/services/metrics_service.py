"""Recording client telemetry and computing playtest metrics (Stage 9)."""
import json
import uuid
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Account,
    Character,
    Charter,
    InheritedCondition,
    MemorySeed,
    Mission,
    Project,
    ProjectContribution,
    Structure,
    TelemetryEvent,
    WorldEvent,
)
from app.rules.errors import RuleViolation
from app.rules.metrics import TELEMETRY_EVENTS, summarise_engagement

MAX_DATA_BYTES = 1000
REQUIRED_DATA = {"memory_viewed": "seed_id", "link_followed": "to"}


# ---------------------------------------------------------------------------
# Recording
# ---------------------------------------------------------------------------

def record_event(
    db: Session, account: Account, event_type: str, character_id: uuid.UUID | None, data: dict
) -> TelemetryEvent:
    if event_type not in TELEMETRY_EVENTS:
        raise RuleViolation("invalid_telemetry", f"Unknown event type '{event_type}'.",
                            {"valid_events": list(TELEMETRY_EVENTS)})
    if len(json.dumps(data)) > MAX_DATA_BYTES:
        raise RuleViolation("invalid_telemetry", "Event data is too large.")
    required = REQUIRED_DATA.get(event_type)
    if required and not isinstance(data.get(required), str):
        raise RuleViolation("invalid_telemetry", f"'{event_type}' needs data.{required}.")

    charter_id = None
    if character_id is not None:
        character = db.get(Character, character_id)
        if character is None:
            raise RuleViolation("character_not_found", "That character does not exist.", http_status=404)
        if character.account_id != account.id:
            raise RuleViolation("not_your_character", "You can only report for your own characters.",
                                http_status=403)
        charter_id = character.charter_id

    event = TelemetryEvent(
        account_id=account.id, character_id=character_id, charter_id=charter_id,
        event_type=event_type, data=data,
    )
    db.add(event)
    db.commit()
    return event


# ---------------------------------------------------------------------------
# Metrics for one Charter
# ---------------------------------------------------------------------------

def charter_metrics(db: Session, charter_id: uuid.UUID) -> dict:
    charter = db.get(Charter, charter_id)
    if charter is None:
        raise RuleViolation("charter_not_found", "That Charter does not exist.", http_status=404)

    settlers = db.scalars(select(Character).where(Character.charter_id == charter.id)).all()
    settler_ids = [str(c.id) for c in settlers]
    names = {str(c.id): c.name for c in settlers}

    events = db.scalars(select(WorldEvent).where(WorldEvent.charter_id == charter.id)).all()
    missions = db.scalars(select(Mission).where(Mission.charter_id == charter.id)).all()
    telemetry = db.scalars(select(TelemetryEvent).where(TelemetryEvent.charter_id == charter.id)).all()

    # Only settlers of Charter 2+ are exposed to an inheritance.
    exposed = settler_ids if charter.number > 1 else []
    reasons = _engagement_reasons(db, charter, events, missions, telemetry) if exposed else {}
    engagement = summarise_engagement(reasons, exposed)

    return {
        "charter_id": charter.id,
        "charter_number": charter.number,
        "status": charter.status,
        "settlers": len(settlers),
        "commands": len(events),
        "commands_by_type": dict(Counter(e.command_type for e in events)),
        "memories_recorded": len(db.scalars(select(MemorySeed.id).where(MemorySeed.charter_id == charter.id)).all()),
        "missions_total": len(missions),
        "missions_completed": sum(1 for m in missions if m.status == "completed"),
        "inherited_conditions": len(db.scalars(
            select(InheritedCondition.id).where(InheritedCondition.charter_id == charter.id)
        ).all()),
        "telemetry_counts": dict(Counter(t.event_type for t in telemetry)),
        "engagement": engagement,
        "engaged_settlers": [
            {"character_id": cid, "name": names.get(cid, "?"), "reasons": sorted(r)}
            for cid, r in reasons.items() if r and cid in names
        ],
    }


def _engagement_reasons(db, charter, events, missions, telemetry) -> dict[str, set[str]]:
    """character id -> set of engagement reasons (see app/rules/metrics.py)."""
    reasons: dict[str, set[str]] = {}

    def add(character_id, reason: str) -> None:
        if character_id is not None:
            reasons.setdefault(str(character_id), set()).add(reason)

    # Structures and memories that existed before this Charter.
    inherited_structures = {
        str(s.id) for s in db.scalars(
            select(Structure).where(Structure.colony_id == charter.colony_id, Structure.charter_id != charter.id)
        ).all()
    }
    earlier_seeds = {
        str(s.id) for s in db.scalars(
            select(MemorySeed).where(MemorySeed.colony_id == charter.colony_id, MemorySeed.charter_id != charter.id)
        ).all()
    }

    for e in events:
        if e.command_type == "repair" and e.effects.get("repair", {}).get("structure_id") in inherited_structures:
            add(e.character_id, "repaired_inherited")

    contributions = db.execute(
        select(ProjectContribution.character_id, Project.charter_id)
        .join(Project, Project.id == ProjectContribution.project_id)
        .where(ProjectContribution.charter_id == charter.id)
    ).all()
    for character_id, project_charter_id in contributions:
        if project_charter_id != charter.id:
            add(character_id, "continued_inherited_project")

    for m in missions:
        if m.status == "completed":
            add(m.completed_by_character_id, "completed_inherited_mission")

    for t in telemetry:
        if t.event_type == "memory_viewed" and t.data.get("seed_id") in earlier_seeds:
            add(t.character_id, "viewed_inherited_memory")
        elif t.event_type == "link_followed":
            add(t.character_id, "followed_history_link")

    return reasons
