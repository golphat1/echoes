"""Playtest support (Stage 9): client telemetry and facilitator metrics."""
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_account, require_facilitator
from app.core.database import get_db
from app.models import Account
from app.services.metrics_service import charter_metrics, record_event

router = APIRouter(tags=["playtest"])


class TelemetryIn(BaseModel):
    event_type: str = Field(examples=["memory_viewed"])
    character_id: uuid.UUID | None = None
    data: dict = Field(default_factory=dict, examples=[{"seed_id": "…"}])


class TelemetryAck(BaseModel):
    recorded: bool
    id: uuid.UUID


class EngagementOut(BaseModel):
    exposed: int
    engaged: int
    iwer: float | None
    by_reason: dict[str, int]


class EngagedSettler(BaseModel):
    character_id: str
    name: str
    reasons: list[str]


class CharterMetrics(BaseModel):
    charter_id: uuid.UUID
    charter_number: int
    status: str
    settlers: int
    commands: int
    commands_by_type: dict[str, int]
    memories_recorded: int
    missions_total: int
    missions_completed: int
    inherited_conditions: int
    telemetry_counts: dict[str, int]
    engagement: EngagementOut
    engaged_settlers: list[EngagedSettler]


@router.post("/telemetry", response_model=TelemetryAck, status_code=201)
def post_telemetry(
    body: TelemetryIn,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> TelemetryAck:
    """Report a client-side engagement event (archive opened, memory viewed…)."""
    event = record_event(db, account, body.event_type, body.character_id, body.data)
    return TelemetryAck(recorded=True, id=event.id)


@router.get("/charters/{charter_id}/metrics", response_model=CharterMetrics)
def get_charter_metrics(
    charter_id: uuid.UUID,
    _: Account = Depends(require_facilitator),
    db: Session = Depends(get_db),
) -> CharterMetrics:
    """Playtest metrics for one Charter, including IWER (facilitators only)."""
    return CharterMetrics(**charter_metrics(db, charter_id))
