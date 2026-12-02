"""Creating worlds, colonies, Charters and characters."""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, Character, Charter, Colony, InventoryItem, World
from app.rules.errors import RuleViolation
from app.rules.resources import RESOURCES
from app.services.charter_service import current_charter

WORLD_NAME = "Aurelia"
COLONY_NAME = "First Light Colony"


def bootstrap_world(db: Session) -> tuple[World, Colony, Charter]:
    """Create Aurelia, one colony and Charter 1. Safe to call repeatedly:
    if they already exist, the existing rows are returned, with the
    colony's current open Charter.
    """
    world = db.scalar(select(World).where(World.name == WORLD_NAME))
    if world is None:
        world = World(name=WORLD_NAME)
        db.add(world)
        db.flush()  # assigns world.id without committing

    colony = db.scalar(
        select(Colony).where(Colony.world_id == world.id, Colony.name == COLONY_NAME)
    )
    if colony is None:
        colony = Colony(world_id=world.id, name=COLONY_NAME)
        db.add(colony)
        db.flush()

    # Return the colony's CURRENT open Charter. Only create Charter 1 when the
    # colony has never had one; after a seal, the open Charter is 2, 3, ...
    charter = current_charter(db, colony.id)
    if charter is None:
        has_any = db.scalar(select(Charter.id).where(Charter.colony_id == colony.id).limit(1))
        if has_any is not None:
            raise RuleViolation("no_open_charter", "This colony has no open Charter.", http_status=409)
        charter = Charter(colony_id=colony.id, number=1, unlocks=[])
        db.add(charter)

    db.commit()
    return world, colony, charter


def create_character(
    db: Session,
    charter_id: uuid.UUID,
    name: str,
    background: str,
    ancestor_id: uuid.UUID | None = None,
    account: Account | None = None,
) -> Character:
    charter = db.get(Charter, charter_id)
    if charter is None:
        raise RuleViolation("charter_not_found", "That Charter does not exist.", http_status=404)
    if charter.status != "open":
        raise RuleViolation("charter_sealed", "That Charter is sealed.", http_status=409)

    if account is not None and not account.is_facilitator:
        # Stage 6: one character per player per Charter, so one vote each.
        existing = db.scalar(
            select(Character.id).where(Character.charter_id == charter_id, Character.account_id == account.id)
        )
        if existing is not None:
            raise RuleViolation("already_settled", "You already have a character in this Charter.",
                                {"character_id": str(existing)}, http_status=409)

    if ancestor_id is not None:
        _check_ancestor(db, ancestor_id, charter, account)

    character = Character(
        charter_id=charter_id, name=name, background=background, ancestor_id=ancestor_id,
        account_id=account.id if account else None,
    )
    # One inventory row per resource, starting at zero, so later code never
    # has to handle "row missing".
    character.inventory = [InventoryItem(resource=r, quantity=0) for r in RESOURCES]
    db.add(character)
    db.commit()
    return character


def _check_ancestor(db: Session, ancestor_id: uuid.UUID, new_charter: Charter, account: Account | None) -> None:
    """An ancestor must have lived in an EARLIER, SEALED Charter of the SAME colony,
    and (Stage 6) must belong to the same account: you continue your own line."""
    ancestor = db.get(Character, ancestor_id)
    if ancestor is None:
        raise RuleViolation("ancestor_not_found", "That ancestor does not exist.", http_status=404)
    if account is not None and ancestor.account_id != account.id:
        raise RuleViolation("ancestor_invalid", "You can only continue your own family line.")

    old_charter = db.get(Charter, ancestor.charter_id)
    if old_charter.colony_id != new_charter.colony_id:
        raise RuleViolation("ancestor_invalid", "An ancestor must come from the same colony.")
    if old_charter.status != "sealed" or old_charter.number >= new_charter.number:
        raise RuleViolation(
            "ancestor_invalid",
            "An ancestor must come from an earlier, sealed Charter.",
            {"ancestor_charter_number": old_charter.number, "new_charter_number": new_charter.number},
        )


def inventory_dict(character: Character) -> dict[str, int]:
    return {item.resource: item.quantity for item in character.inventory}
