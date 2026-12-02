"""An account's Legacy record: its characters across Charters and what the
Witness remembers about them. Everything is computed from verified history.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, Character, Charter, Colony, MemorySeed, Project, ProjectContribution, Structure, Vote
from app.rules.legacy import LegacyStats, earned_titles
from app.schemas.auth import AccountOut, LegacyCharacter, LegacyOut, LegacyTitle


def build_legacy(db: Session, account: Account) -> LegacyOut:
    characters = db.scalars(
        select(Character).where(Character.account_id == account.id).order_by(Character.created_at)
    ).all()
    character_ids = {str(c.id) for c in characters}
    raw_ids = [c.id for c in characters]

    rows: list[LegacyCharacter] = []
    founded = False
    colony_ids = set()
    for c in characters:
        charter = db.get(Charter, c.charter_id)
        colony = db.get(Colony, charter.colony_id)
        colony_ids.add(colony.id)
        rows.append(LegacyCharacter(
            id=c.id, name=c.name, background=c.background,
            colony_id=colony.id, colony_name=colony.name,
            charter_id=charter.id, charter_number=charter.number, charter_status=charter.status, ancestor_id=c.ancestor_id,
        ))

    # Memories: participants is a JSON list, so we filter in Python. Fine at
    # prototype scale; a join table would replace this if colonies grow large.
    seeds = db.scalars(
        select(MemorySeed).where(MemorySeed.colony_id.in_(colony_ids)).order_by(MemorySeed.created_at)
    ).all() if colony_ids else []
    mine = [s for s in seeds if character_ids & set(s.participants)]

    first_charter_ids = {
        str(c.id) for c in characters if db.get(Charter, c.charter_id).number == 1
    }
    founded = any(first_charter_ids & set(s.participants) for s in mine)

    structures_built = len(db.scalars(
        select(Structure.id).where(Structure.built_by_character_id.in_(raw_ids))
    ).all()) if raw_ids else 0
    votes = len(db.scalars(select(Vote.id).where(Vote.character_id.in_(raw_ids))).all()) if raw_ids else 0
    completed_projects = len(set(db.scalars(
        select(Project.id)
        .join(ProjectContribution, ProjectContribution.project_id == Project.id)
        .where(ProjectContribution.character_id.in_(raw_ids), Project.status == "completed")
    ).all())) if raw_ids else 0

    stats = LegacyStats(
        characters=len(characters),
        founded=founded,
        heirs=sum(1 for c in characters if c.ancestor_id is not None),
        memories=len(mine),
        structures_built=structures_built,
        restorations=sum(1 for s in mine if s.seed_type == "structure_repaired"),
        votes=votes,
        completed_projects=completed_projects,
    )

    return LegacyOut(
        account=AccountOut.model_validate(account),
        characters=rows,
        memories=[s.title for s in mine],
        stats=stats.__dict__,
        titles=[LegacyTitle(**t) for t in earned_titles(stats)],
    )
