"""Inherited missions: create them at seal time, complete them during play."""
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Character, Charter, Colony, Mission, Project, Structure, WorldEvent
from app.models.base import utc_now
from app.rules.missions import MissionPlan, WorldState, is_complete


def create_missions(db: Session, charter: Charter, plans: Sequence[MissionPlan]) -> list[Mission]:
    missions = [
        Mission(
            charter_id=charter.id,
            mission_type=plan.mission_type,
            title=plan.title,
            description=plan.description,
            target=dict(plan.target),
        )
        for plan in plans
    ]
    db.add_all(missions)
    db.flush()
    return missions


def check_missions(
    db: Session,
    *,
    charter: Charter,
    colony: Colony,
    character: Character | None = None,
    event: WorldEvent | None = None,
) -> list[Mission]:
    """Mark open missions complete if the world now satisfies them.

    Runs inside a transaction: after a player command (with character and
    event), or after a day passes (Stage 5: neither, since time did it).
    """
    open_missions = db.scalars(
        select(Mission).where(Mission.charter_id == charter.id, Mission.status == "open")
    ).all()
    if not open_missions:
        return []

    world = WorldState(
        water_supply=colony.water_supply,
        water_demand=colony.water_demand,
        structure_conditions={
            str(s.id): s.condition
            for s in db.scalars(select(Structure).where(Structure.colony_id == colony.id)).all()
        },
        project_statuses={
            str(p.id): p.status
            for p in db.scalars(select(Project).where(Project.colony_id == colony.id)).all()
        },
        food_production=colony.food_production,
    )

    completed = []
    for mission in open_missions:
        if is_complete(mission.mission_type, mission.target, world):
            mission.status = "completed"
            mission.completed_at = utc_now()
            mission.completed_by_character_id = character.id if character else None
            mission.completed_event_id = event.id if event else None
            completed.append(mission)
    db.flush()
    return completed
