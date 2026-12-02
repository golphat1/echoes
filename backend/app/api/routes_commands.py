"""The single write endpoint for gameplay."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import current_account
from app.core.database import get_db
from app.models import Account
from app.schemas.commands import CommandRequest, CommandResult
from app.services.command_service import execute_command

router = APIRouter(tags=["commands"])


@router.post("/commands", response_model=CommandResult)
def post_command(
    cmd: CommandRequest,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> CommandResult:
    """Validate and apply one player command.

    Rejected commands return 4xx with {"detail": {"code", "message", "details"}}
    and change nothing.
    """
    return execute_command(db, cmd, account)
