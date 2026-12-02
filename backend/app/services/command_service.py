"""Executing player commands: the server's authority over the world.

Flow for every command:
  1. Already applied? (same client_command_id) -> return the stored result.
  2. Load and lock the rows that will change.
  3. Ask the pure rules whether the action is allowed.
  4. Apply the effects.
  5. Record one WorldEvent describing exactly what changed.
  6. Let the Witness turn the event into Memory Seeds (Stage 2).
  7. Check whether any inherited mission is now complete (Stage 4).
  8. Commit everything in ONE transaction, or nothing at all.

Gather and build are handled here. The Stage 4 actions (vote, start_project,
contribute, repair) live in society_actions.py; each handler has the same
shape: take the ActionContext, change the world, return the effects dict.
"""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Character, Charter, Colony, InventoryItem, MemorySeed, Mission, WorldEvent
from app.rules.errors import RuleViolation
from app.rules.resources import plan_gather
from app.rules.structures import plan_build
from app.schemas.commands import (
    BuildAction,
    CommandRequest,
    CommandResult,
    ContributeAction,
    GatherAction,
    MissionBrief,
    RepairAction,
    StartProjectAction,
    VoteAction,
)
from app.schemas.memory import MemorySeedBrief
from app.schemas.world import ColonyState
from app.services import mission_service, society_actions, witness
from app.services.society_actions import ActionContext


def execute_command(db: Session, cmd: CommandRequest, account: Account) -> CommandResult:
    # Stage 6: ownership is checked first, even before the retry lookup,
    # so nobody can read another player's results by replaying their ids.
    character = db.get(Character, cmd.character_id)
    if character is None:
        raise RuleViolation("character_not_found", "That character does not exist.", http_status=404)
    if character.account_id != account.id:
        raise RuleViolation("not_your_character", "You can only command your own characters.", http_status=403)

    existing = _find_existing_event(db, cmd)
    if existing is not None:
        return _result_from_event(db, existing, duplicate=True)

    try:
        event = _apply(db, cmd)
        db.commit()
    except RuleViolation:
        db.rollback()  # nothing from a rejected command may persist
        raise
    except IntegrityError:
        # Two identical requests raced each other; the other one won.
        db.rollback()
        existing = _find_existing_event(db, cmd)
        if existing is None:
            raise
        return _result_from_event(db, existing, duplicate=True)

    return _result_from_event(db, event, duplicate=False)


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #


def _find_existing_event(db: Session, cmd: CommandRequest) -> WorldEvent | None:
    return db.scalar(
        select(WorldEvent).where(
            WorldEvent.character_id == cmd.character_id,
            WorldEvent.client_command_id == cmd.client_command_id,
        )
    )


def _apply(db: Session, cmd: CommandRequest) -> WorldEvent:
    character = db.get(Character, cmd.character_id)
    if character is None:
        raise RuleViolation("character_not_found", "That character does not exist.", http_status=404)

    # SELECT ... FOR UPDATE locks these rows in PostgreSQL until commit, so two
    # simultaneous commands cannot both spend the same resources.
    # (SQLite, used in tests, ignores FOR UPDATE; that is fine for tests.)
    charter = db.scalar(select(Charter).where(Charter.id == character.charter_id).with_for_update())
    if charter.status != "open":
        raise RuleViolation("charter_sealed", "This Charter is sealed; the world is read-only.", http_status=409)

    colony = db.scalar(select(Colony).where(Colony.id == charter.colony_id).with_for_update())
    items = db.scalars(
        select(InventoryItem).where(InventoryItem.character_id == character.id).with_for_update()
    ).all()
    inventory = {item.resource: item for item in items}

    # Remember the colony as it was, so the Witness can see what changed.
    before = witness.snapshot(colony)

    ctx = ActionContext(db=db, character=character, charter=charter, colony=colony, inventory=inventory)
    action = cmd.action
    if isinstance(action, GatherAction):
        effects = _gather(action, ctx)
    elif isinstance(action, BuildAction):
        effects = _build(action, ctx)
    elif isinstance(action, VoteAction):
        effects = society_actions.vote(action, ctx)
    elif isinstance(action, StartProjectAction):
        effects = society_actions.start_project(action, ctx)
    elif isinstance(action, ContributeAction):
        effects = society_actions.contribute(action, ctx)
    elif isinstance(action, RepairAction):
        effects = society_actions.repair(action, ctx)
    else:  # pragma: no cover - Pydantic prevents this
        raise RuleViolation("unknown_command", "Unknown command type.")

    event = WorldEvent(
        charter_id=charter.id,
        character_id=character.id,
        client_command_id=cmd.client_command_id,
        command_type=action.type,
        day=colony.day,
        payload=action.model_dump(mode="json"),
        effects=effects,
    )
    db.add(event)
    db.flush()  # surfaces the unique-constraint error here if a duplicate raced in

    witness.observe(db, event=event, character=character, charter=charter, colony=colony, before=before)
    mission_service.check_missions(db, charter=charter, colony=colony, character=character, event=event)
    return event


def _gather(action: GatherAction, ctx: ActionContext) -> dict:
    plan = plan_gather(action.source, ctx.charter.metal_salvaged)

    ctx.inventory[plan.resource].quantity += plan.amount
    if plan.resource == "metal":
        ctx.charter.metal_salvaged += plan.amount

    return {"inventory": {plan.resource: plan.amount}}


def _build(action: BuildAction, ctx: ActionContext) -> dict:
    quantities = {resource: item.quantity for resource, item in ctx.inventory.items()}
    spec = plan_build(action.structure, quantities, set(ctx.charter.unlocks))

    for resource, cost in spec.cost.items():
        ctx.inventory[resource].quantity -= cost

    structure = society_actions.place_structure(ctx, spec)

    return {
        "inventory": {resource: -cost for resource, cost in spec.cost.items()},
        "colony": dict(spec.effects),
        "structure": {"id": str(structure.id), "type": spec.key},
    }


def _result_from_event(db: Session, event: WorldEvent, duplicate: bool) -> CommandResult:
    character = db.get(Character, event.character_id)
    charter = db.get(Charter, event.charter_id)
    colony = db.get(Colony, charter.colony_id)
    db.refresh(character)
    db.refresh(colony)
    memories = db.scalars(
        select(MemorySeed).where(MemorySeed.source_event_id == event.id).order_by(MemorySeed.created_at)
    ).all()
    missions = db.scalars(select(Mission).where(Mission.completed_event_id == event.id)).all()
    return CommandResult(
        accepted=True,
        duplicate=duplicate,
        event_id=event.id,
        command_type=event.command_type,
        effects=event.effects,
        inventory={item.resource: item.quantity for item in character.inventory},
        colony=ColonyState.model_validate(colony),
        memories=[MemorySeedBrief.model_validate(m) for m in memories],
        missions_completed=[MissionBrief.model_validate(m) for m in missions],
    )
