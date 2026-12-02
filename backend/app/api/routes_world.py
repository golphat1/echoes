"""Read-mostly routes: characters, colonies, event history."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_account
from app.core.database import get_db
from app.models import Account, Character, Charter, Colony, World, Structure, WorldEvent
from app.rules.errors import RuleViolation
from app.schemas.world import (
    CharacterCreate,
    CharacterOut,
    ColonyOut,
    ColonySummary,
    ColonyState,
    EventOut,
    StructureOut,
)
from app.services.charter_service import current_charter
from app.services.setup_service import create_character, inventory_dict

router = APIRouter(tags=["world"])


def _character_out(character: Character) -> CharacterOut:
    return CharacterOut(
        id=character.id,
        charter_id=character.charter_id,
        name=character.name,
        background=character.background,
        ancestor_id=character.ancestor_id,
        account_id=character.account_id,
        inventory=inventory_dict(character),
    )


@router.post("/characters", response_model=CharacterOut, status_code=201)
def post_character(
    body: CharacterCreate,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> CharacterOut:
    """Create a character for the logged-in account (players: one per Charter)."""
    character = create_character(db, body.charter_id, body.name, body.background, body.ancestor_id, account)
    return _character_out(character)


@router.get("/characters/{character_id}", response_model=CharacterOut)
def get_character(character_id: uuid.UUID, db: Session = Depends(get_db)) -> CharacterOut:
    character = db.get(Character, character_id)
    if character is None:
        raise RuleViolation("character_not_found", "That character does not exist.", http_status=404)
    return _character_out(character)


@router.get("/colonies", response_model=list[ColonySummary])
def list_colonies(db: Session = Depends(get_db)) -> list[ColonySummary]:
    """Every colony with its open Charter. Public: a client calls this before settling."""
    result = []
    for colony in db.scalars(select(Colony).order_by(Colony.created_at)).all():
        world = db.get(World, colony.world_id)
        charter = current_charter(db, colony.id)
        result.append(ColonySummary(
            id=colony.id,
            name=colony.name,
            world_name=world.name,
            day=colony.day,
            stage=colony.stage,
            current_charter_id=charter.id if charter else None,
            current_charter_number=charter.number if charter else None,
        ))
    return result


@router.get("/colonies/{colony_id}", response_model=ColonyOut)
def get_colony(colony_id: uuid.UUID, db: Session = Depends(get_db)) -> ColonyOut:
    colony = db.get(Colony, colony_id)
    if colony is None:
        raise RuleViolation("colony_not_found", "That colony does not exist.", http_status=404)
    structures = db.scalars(
        select(Structure).where(Structure.colony_id == colony_id).order_by(Structure.created_at)
    ).all()
    state = ColonyState.model_validate(colony).model_dump()
    return ColonyOut(**state, structures=[StructureOut.model_validate(s) for s in structures])


@router.get("/charters/{charter_id}/events", response_model=list[EventOut])
def get_charter_events(charter_id: uuid.UUID, db: Session = Depends(get_db)) -> list[EventOut]:
    if db.get(Charter, charter_id) is None:
        raise RuleViolation("charter_not_found", "That Charter does not exist.", http_status=404)
    events = db.scalars(
        select(WorldEvent).where(WorldEvent.charter_id == charter_id).order_by(WorldEvent.created_at)
    ).all()
    return [EventOut.model_validate(e) for e in events]
