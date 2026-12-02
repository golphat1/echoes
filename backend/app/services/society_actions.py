"""Stage 4 command handlers: vote, start_project, contribute, repair.

Each handler:
  - receives an ActionContext with the already-locked rows,
  - asks pure rules whether the action is allowed (raising RuleViolation if not),
  - changes the world,
  - returns the `effects` dict that becomes part of the WorldEvent.

The handlers never commit. command_service commits once for everything.
"""
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Character,
    Charter,
    Colony,
    Decision,
    InventoryItem,
    Project,
    ProjectContribution,
    Structure,
    Vote,
)
from app.models.base import utc_now
from app.rules import decisions as decision_rules
from app.rules import projects as project_rules
from app.rules.errors import RuleViolation
from app.rules.inheritance import WORKING_THRESHOLD
from app.rules.structures import FULL_CONDITION, STRUCTURES, StructureSpec, check_available, plan_repair
from app.schemas.commands import ContributeAction, RepairAction, StartProjectAction, VoteAction


@dataclass
class ActionContext:
    db: Session
    character: Character
    charter: Charter
    colony: Colony
    inventory: dict[str, InventoryItem]

    def quantities(self) -> dict[str, int]:
        return {resource: item.quantity for resource, item in self.inventory.items()}


def place_structure(ctx: ActionContext, spec: StructureSpec) -> Structure:
    """Create a structure and apply its effects to the colony."""
    structure = Structure(
        colony_id=ctx.colony.id,
        charter_id=ctx.charter.id,
        built_by_character_id=ctx.character.id,
        structure_type=spec.key,
    )
    ctx.db.add(structure)
    for column, delta in spec.effects.items():
        setattr(ctx.colony, column, getattr(ctx.colony, column) + delta)
    ctx.db.flush()  # assigns structure.id
    return structure


# --------------------------------------------------------------------------- #
# vote
# --------------------------------------------------------------------------- #


def vote(action: VoteAction, ctx: ActionContext) -> dict:
    decision_rules.validate_vote(action.decision, action.option)
    db = ctx.db

    decision = db.scalar(
        select(Decision)
        .where(Decision.charter_id == ctx.charter.id, Decision.decision_key == action.decision)
        .with_for_update()
    )
    if decision is None:
        # The first vote in a Charter opens the decision.
        decision = Decision(charter_id=ctx.charter.id, decision_key=action.decision, counts={}, applied_effects={})
        db.add(decision)
        db.flush()
    elif decision.status != "open":
        raise RuleViolation("decision_closed", "This vote has already closed.", http_status=409)

    already = db.scalar(
        select(Vote.id).where(Vote.decision_id == decision.id, Vote.character_id == ctx.character.id)
    )
    if already is not None:
        raise RuleViolation("already_voted", "You have already voted on this.", http_status=409)

    db.add(Vote(decision_id=decision.id, character_id=ctx.character.id, option=action.option))
    return {"vote": {"decision": action.decision, "option": action.option, "decision_id": str(decision.id)}}


# --------------------------------------------------------------------------- #
# projects
# --------------------------------------------------------------------------- #


def start_project(action: StartProjectAction, ctx: ActionContext) -> dict:
    spec = check_available(action.structure, set(ctx.charter.unlocks))
    project = Project(
        colony_id=ctx.colony.id,
        charter_id=ctx.charter.id,
        started_by_character_id=ctx.character.id,
        structure_type=spec.key,
        cost=dict(spec.cost),
    )
    ctx.db.add(project)
    ctx.db.flush()
    return {"project": {"id": str(project.id), "type": spec.key, "started": True, "progress": 0}}


def project_totals(db: Session, project_id) -> dict[str, int]:
    """Total of each resource contributed to a project so far."""
    rows = db.execute(
        select(ProjectContribution.resource, func.sum(ProjectContribution.amount))
        .where(ProjectContribution.project_id == project_id)
        .group_by(ProjectContribution.resource)
    ).all()
    return {resource: int(total) for resource, total in rows}


def project_contributor_ids(db: Session, project_id) -> list[str]:
    ids = db.scalars(
        select(ProjectContribution.character_id).where(ProjectContribution.project_id == project_id).distinct()
    ).all()
    return sorted(str(i) for i in ids)


def contribute(action: ContributeAction, ctx: ActionContext) -> dict:
    db = ctx.db
    project = db.scalar(select(Project).where(Project.id == action.project_id).with_for_update())
    if project is None or project.colony_id != ctx.colony.id:
        raise RuleViolation("project_not_found", "That project does not exist in this colony.", http_status=404)
    if project.status != "active":
        raise RuleViolation("project_completed", "That project is already finished.", http_status=409)

    # A project's structure might have been locked by a later decision.
    spec = check_available(project.structure_type, set(ctx.charter.unlocks))

    contributed = project_totals(db, project.id)
    item = ctx.inventory.get(action.resource)
    accepted = project_rules.plan_contribution(
        cost=project.cost,
        contributed=contributed,
        resource=action.resource,
        amount=action.amount,
        have=item.quantity if item else 0,
    )

    item.quantity -= accepted
    db.add(ProjectContribution(
        project_id=project.id,
        character_id=ctx.character.id,
        charter_id=ctx.charter.id,
        resource=action.resource,
        amount=accepted,
    ))
    db.flush()

    contributed[action.resource] = contributed.get(action.resource, 0) + accepted
    effects: dict = {
        "inventory": {action.resource: -accepted},
        "project": {
            "id": str(project.id),
            "type": project.structure_type,
            "progress": project_rules.progress(project.cost, contributed),
            "completed": False,
        },
    }

    if project_rules.is_complete(project.cost, contributed):
        structure = place_structure(ctx, spec)
        project.status = "completed"
        project.structure_id = structure.id
        project.completed_at = utc_now()
        effects["project"]["completed"] = True
        effects["colony"] = dict(spec.effects)
        effects["structure"] = {"id": str(structure.id), "type": spec.key}
        effects["cost"] = dict(project.cost)
        effects["contributor_ids"] = project_contributor_ids(db, project.id)

    return effects


# --------------------------------------------------------------------------- #
# repair
# --------------------------------------------------------------------------- #


def repair(action: RepairAction, ctx: ActionContext) -> dict:
    db = ctx.db
    structure = db.scalar(select(Structure).where(Structure.id == action.structure_id).with_for_update())
    if structure is None or structure.colony_id != ctx.colony.id:
        raise RuleViolation("structure_not_found", "That structure does not exist in this colony.", http_status=404)

    cost = plan_repair(structure.structure_type, structure.condition, ctx.quantities())
    for resource, amount in cost.items():
        ctx.inventory[resource].quantity -= amount

    condition_before = structure.condition
    structure.condition = FULL_CONDITION

    effects: dict = {
        "inventory": {resource: -amount for resource, amount in cost.items()},
        "repair": {
            "structure_id": str(structure.id),
            "type": structure.structure_type,
            "condition_before": condition_before,
        },
    }

    # A structure that had stopped working gets its effects back.
    if condition_before < WORKING_THRESHOLD:
        restored = dict(STRUCTURES[structure.structure_type].effects)
        for column, delta in restored.items():
            setattr(ctx.colony, column, getattr(ctx.colony, column) + delta)
        effects["colony"] = restored

    return effects
