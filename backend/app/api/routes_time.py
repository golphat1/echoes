"""Advancing time (Stage 5). A facilitator action until a scheduler exists."""
import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_facilitator
from app.core.database import get_db
from app.models import Account
from app.schemas.commands import MissionBrief
from app.schemas.memory import MemorySeedBrief
from app.schemas.world import ColonyState
from app.services.time_service import MAX_DAYS_PER_CALL, advance_days

router = APIRouter(tags=["time"])


class DayOut(BaseModel):
    day: int                 # the day that was simulated
    water_shortfall: int     # water the colony lacked, after using storage
    food_grown: int
    hungry: bool
    memories: list[MemorySeedBrief]
    missions_completed: list[MissionBrief]


class AdvanceResult(BaseModel):
    colony: ColonyState      # state after the last simulated day
    days: list[DayOut]


@router.post("/colonies/{colony_id}/advance", response_model=AdvanceResult)
def post_advance(
    colony_id: uuid.UUID,
    days: int = Query(1, ge=1, le=MAX_DAYS_PER_CALL),
    _: Account = Depends(require_facilitator),
    db: Session = Depends(get_db),
) -> AdvanceResult:
    """Simulate `days` days: water, food, river, stage. Turning points become memories."""
    outcome = advance_days(db, colony_id, days)
    return AdvanceResult(
        colony=ColonyState.model_validate(outcome.colony),
        days=[
            DayOut(
                day=r.day,
                water_shortfall=r.water_shortfall,
                food_grown=r.food_grown,
                hungry=r.hungry,
                memories=[MemorySeedBrief.model_validate(m) for m in r.memories],
                missions_completed=[MissionBrief.model_validate(m) for m in r.missions_completed],
            )
            for r in outcome.days
        ],
    )
