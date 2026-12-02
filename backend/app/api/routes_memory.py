"""The Memory Archive: read-only access to the Witness's records."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Colony, MemoryLink, MemorySeed
from app.rules.errors import RuleViolation
from app.schemas.memory import (
    ArchiveOut,
    LinkedSeed,
    MemoryLinkOut,
    MemorySeedBrief,
    MemorySeedDetail,
    MemorySeedOut,
)

router = APIRouter(tags=["memory"])


@router.get("/colonies/{colony_id}/archive", response_model=ArchiveOut)
def get_archive(colony_id: uuid.UUID, db: Session = Depends(get_db)) -> ArchiveOut:
    """Every Memory Seed in a colony, oldest first, plus the links between them."""
    if db.get(Colony, colony_id) is None:
        raise RuleViolation("colony_not_found", "That colony does not exist.", http_status=404)

    seeds = db.scalars(
        select(MemorySeed).where(MemorySeed.colony_id == colony_id).order_by(MemorySeed.created_at)
    ).all()
    links = db.scalars(
        select(MemoryLink)
        .join(MemorySeed, MemoryLink.to_seed_id == MemorySeed.id)
        .where(MemorySeed.colony_id == colony_id)
        .order_by(MemoryLink.created_at)
    ).all()

    return ArchiveOut(
        colony_id=colony_id,
        seeds=[MemorySeedOut.model_validate(s) for s in seeds],
        links=[MemoryLinkOut.model_validate(link) for link in links],
    )


@router.get("/memory-seeds/{seed_id}", response_model=MemorySeedDetail)
def get_memory_seed(seed_id: uuid.UUID, db: Session = Depends(get_db)) -> MemorySeedDetail:
    """One seed with what caused it and what it led to."""
    seed = db.get(MemorySeed, seed_id)
    if seed is None:
        raise RuleViolation("memory_not_found", "The Witness has no such record.", http_status=404)

    incoming = db.scalars(select(MemoryLink).where(MemoryLink.to_seed_id == seed_id)).all()
    outgoing = db.scalars(select(MemoryLink).where(MemoryLink.from_seed_id == seed_id)).all()

    def linked(link: MemoryLink, other_id: uuid.UUID) -> LinkedSeed:
        return LinkedSeed(link_type=link.link_type, seed=MemorySeedBrief.model_validate(db.get(MemorySeed, other_id)))

    return MemorySeedDetail(
        **MemorySeedOut.model_validate(seed).model_dump(),
        causes=[linked(link, link.from_seed_id) for link in incoming],
        consequences=[linked(link, link.to_seed_id) for link in outgoing],
    )
