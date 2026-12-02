"""Charters: listing, sealing and reading what was inherited.

NOTE: there is no login yet, so anyone can seal a Charter. In the prototype
the playtest facilitator does it between Group A and Group B. When accounts
arrive, sealing becomes an admin-only action.
"""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_facilitator
from app.core.database import get_db
from app.models import Account, Charter, CharterSnapshot, Colony, InheritedCondition
from app.rules.errors import RuleViolation
from app.schemas.charters import (
    CharterOut,
    InheritanceOut,
    InheritedConditionOut,
    SealResult,
    SnapshotOut,
)
from app.schemas.memory import MemorySeedBrief
from app.schemas.society import MissionOut
from app.services.charter_service import seal_charter

router = APIRouter(tags=["charters"])


def _get_charter(db: Session, charter_id: uuid.UUID) -> Charter:
    charter = db.get(Charter, charter_id)
    if charter is None:
        raise RuleViolation("charter_not_found", "That Charter does not exist.", http_status=404)
    return charter


@router.get("/colonies/{colony_id}/charters", response_model=list[CharterOut])
def list_charters(colony_id: uuid.UUID, db: Session = Depends(get_db)) -> list[CharterOut]:
    """All Charters of a colony, oldest first. The open one is the current one."""
    if db.get(Colony, colony_id) is None:
        raise RuleViolation("colony_not_found", "That colony does not exist.", http_status=404)
    charters = db.scalars(select(Charter).where(Charter.colony_id == colony_id).order_by(Charter.number)).all()
    return [CharterOut.model_validate(c) for c in charters]


@router.get("/charters/{charter_id}", response_model=CharterOut)
def get_charter(charter_id: uuid.UUID, db: Session = Depends(get_db)) -> CharterOut:
    return CharterOut.model_validate(_get_charter(db, charter_id))


@router.post("/charters/{charter_id}/seal", response_model=SealResult)
def post_seal(
    charter_id: uuid.UUID,
    _: Account = Depends(require_facilitator),
    db: Session = Depends(get_db),
) -> SealResult:
    """Seal an open Charter, snapshot the world and open the next Charter on the inherited state."""
    outcome = seal_charter(db, charter_id)
    return SealResult(
        sealed_charter=CharterOut.model_validate(outcome.sealed),
        snapshot=SnapshotOut.model_validate(outcome.snapshot),
        seal_memory=MemorySeedBrief.model_validate(outcome.seal_seed),
        next_charter=CharterOut.model_validate(outcome.next_charter),
        inherited_conditions=[InheritedConditionOut.model_validate(c) for c in outcome.conditions],
        missions=[MissionOut.model_validate(m) for m in outcome.missions],
    )


@router.get("/charters/{charter_id}/inheritance", response_model=InheritanceOut)
def get_inheritance(charter_id: uuid.UUID, db: Session = Depends(get_db)) -> InheritanceOut:
    """What this Charter inherited: the previous snapshot plus the conditions."""
    charter = _get_charter(db, charter_id)
    conditions = db.scalars(
        select(InheritedCondition)
        .where(InheritedCondition.charter_id == charter.id)
        .order_by(InheritedCondition.created_at)
    ).all()

    previous = db.scalar(
        select(Charter).where(Charter.colony_id == charter.colony_id, Charter.number == charter.number - 1)
    )
    previous_snapshot = None
    if previous is not None:
        previous_snapshot = db.scalar(select(CharterSnapshot).where(CharterSnapshot.charter_id == previous.id))

    return InheritanceOut(
        charter_id=charter.id,
        from_charter_id=previous.id if previous else None,
        previous_snapshot=SnapshotOut.model_validate(previous_snapshot) if previous_snapshot else None,
        conditions=[InheritedConditionOut.model_validate(c) for c in conditions],
    )
