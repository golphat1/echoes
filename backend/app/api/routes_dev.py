"""Developer-only routes. Only mounted when ENABLE_DEV_ROUTES=true."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.world import BootstrapResponse
from app.services.setup_service import bootstrap_world

router = APIRouter(prefix="/dev", tags=["dev"])


@router.post("/bootstrap", response_model=BootstrapResponse)
def bootstrap(db: Session = Depends(get_db)) -> BootstrapResponse:
    """Create (or return) Aurelia, the First Light Colony and Charter 1."""
    world, colony, charter = bootstrap_world(db)
    return BootstrapResponse(world_id=world.id, colony_id=colony.id, charter_id=charter.id)
