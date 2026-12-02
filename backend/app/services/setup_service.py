"""Creating worlds, colonies, Charters and characters."""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Character, Charter, Colony, InventoryItem, World
from app.rules.errors import RuleViolation
from app.rules.resources import RESOURCES

WORLD_NAME = "Aurelia"
COLONY_NAME = "First Light Colony"


def bootstrap_world(db: Session) -> tuple[World, Colony, Charter]:
    """Create Aurelia, one colony and Charter 1. Safe to call repeatedly:
    if they already exist, the existing rows are returned.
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

    charter = db.scalar(
        select(Charter).where(Charter.colony_id == colony.id, Charter.number == 1)
    )
    if charter is None:
        charter = Charter(colony_id=colony.id, number=1, unlocks=[])
        db.add(charter)

    db.commit()
    return world, colony, charter


def create_character(db: Session, charter_id: uuid.UUID, name: str, background: str) -> Character:
    charter = db.get(Charter, charter_id)
    if charter is None:
        raise RuleViolation("charter_not_found", "That Charter does not exist.", http_status=404)
    if charter.status != "open":
        raise RuleViolation("charter_sealed", "That Charter is sealed.", http_status=409)

    character = Character(charter_id=charter_id, name=name, background=background)
    # One inventory row per resource, starting at zero, so later code never
    # has to handle "row missing".
    character.inventory = [InventoryItem(resource=r, quantity=0) for r in RESOURCES]
    db.add(character)
    db.commit()
    return character


def inventory_dict(character: Character) -> dict[str, int]:
    return {item.resource: item.quantity for item in character.inventory}
