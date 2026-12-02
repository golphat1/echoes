"""Decisions, projects and missions (Stage 4).

Players act through POST /commands (vote, start_project, contribute, repair).
These routes are for reading, plus closing a vote, which the facilitator does.
"""
import uuid
from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_facilitator
from app.core.database import get_db
from app.models import Account, Charter, Colony, Decision, Mission, Project, Vote
from app.rules import decisions as decision_rules
from app.rules import projects as project_rules
from app.rules.errors import RuleViolation
from app.schemas.memory import MemorySeedBrief
from app.schemas.society import DecisionCloseResult, DecisionOut, MissionOut, ProjectOut
from app.schemas.world import ColonyState
from app.services.decision_service import close_decision
from app.services.society_actions import project_contributor_ids, project_totals

router = APIRouter(tags=["society"])


def _charter_or_404(db: Session, charter_id: uuid.UUID) -> Charter:
    charter = db.get(Charter, charter_id)
    if charter is None:
        raise RuleViolation("charter_not_found", "That Charter does not exist.", http_status=404)
    return charter


def _decision_out(db: Session, decision: Decision) -> DecisionOut:
    counts = decision.counts
    if decision.status != "closed":
        options = decision_rules.DECISIONS[decision.decision_key]
        live = Counter(db.scalars(select(Vote.option).where(Vote.decision_id == decision.id)).all())
        counts = {option: live.get(option, 0) for option in options}
    return DecisionOut(
        id=decision.id,
        charter_id=decision.charter_id,
        decision_key=decision.decision_key,
        status=decision.status,
        result=decision.result,
        counts=counts,
        closed_at=decision.closed_at,
    )


# ---------------------------------------------------------------- decisions --

@router.get("/charters/{charter_id}/decisions", response_model=list[DecisionOut])
def list_decisions(charter_id: uuid.UUID, db: Session = Depends(get_db)) -> list[DecisionOut]:
    _charter_or_404(db, charter_id)
    decisions = db.scalars(
        select(Decision).where(Decision.charter_id == charter_id).order_by(Decision.created_at)
    ).all()
    return [_decision_out(db, d) for d in decisions]


@router.post("/charters/{charter_id}/decisions/{decision_key}/close", response_model=DecisionCloseResult)
def post_close_decision(
    charter_id: uuid.UUID,
    decision_key: str,
    _: Account = Depends(require_facilitator),
    db: Session = Depends(get_db),
):
    """Count the votes and put the result into effect (facilitator action)."""
    outcome = close_decision(db, charter_id, decision_key)
    charter = db.get(Charter, charter_id)
    colony = db.get(Colony, charter.colony_id)
    return DecisionCloseResult(
        decision=_decision_out(db, outcome.decision),
        memory=MemorySeedBrief.model_validate(outcome.seed),
        previous_result=outcome.previous_result,
        unlocks=list(charter.unlocks),
        colony=ColonyState.model_validate(colony),
    )


# ----------------------------------------------------------------- projects --

def project_out(db: Session, project: Project) -> ProjectOut:
    contributed = project_totals(db, project.id)
    return ProjectOut(
        id=project.id,
        charter_id=project.charter_id,
        structure_type=project.structure_type,
        status=project.status,
        cost=project.cost,
        contributed=contributed,
        remaining=project_rules.remaining(project.cost, contributed),
        progress=project_rules.progress(project.cost, contributed),
        contributor_count=len(project_contributor_ids(db, project.id)),
        structure_id=project.structure_id,
    )


@router.get("/colonies/{colony_id}/projects", response_model=list[ProjectOut])
def list_projects(colony_id: uuid.UUID, db: Session = Depends(get_db)) -> list[ProjectOut]:
    """All community projects in a colony, across every Charter."""
    if db.get(Colony, colony_id) is None:
        raise RuleViolation("colony_not_found", "That colony does not exist.", http_status=404)
    projects = db.scalars(select(Project).where(Project.colony_id == colony_id).order_by(Project.created_at)).all()
    return [project_out(db, p) for p in projects]


# ----------------------------------------------------------------- missions --

@router.get("/charters/{charter_id}/missions", response_model=list[MissionOut])
def list_missions(charter_id: uuid.UUID, db: Session = Depends(get_db)) -> list[MissionOut]:
    """The missions this Charter inherited, open and completed."""
    _charter_or_404(db, charter_id)
    missions = db.scalars(select(Mission).where(Mission.charter_id == charter_id).order_by(Mission.created_at)).all()
    return [MissionOut.model_validate(m) for m in missions]
