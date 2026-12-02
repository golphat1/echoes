"""Accounts: register, log in, who am I, my Legacy."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import current_account
from app.core.config import settings
from app.core.database import get_db
from app.models import Account
from app.schemas.auth import AccountOut, LegacyOut, LoginRequest, RegisterRequest, TokenOut
from app.services import account_service
from app.services.legacy_service import build_legacy

router = APIRouter(tags=["auth"])


@router.post("/auth/register", response_model=AccountOut, status_code=201)
def post_register(body: RegisterRequest, db: Session = Depends(get_db)) -> AccountOut:
    """Create a player account. Facilitators are created with the CLI script."""
    return AccountOut.model_validate(account_service.register(db, body.username, body.password))


@router.post("/auth/login", response_model=TokenOut)
def post_login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    account = account_service.authenticate(db, body.username, body.password)
    return TokenOut(
        access_token=account_service.issue_token(account),
        expires_in_minutes=settings.access_token_minutes,
    )


@router.get("/auth/me", response_model=AccountOut)
def get_me(account: Account = Depends(current_account)) -> AccountOut:
    return AccountOut.model_validate(account)


@router.get("/accounts/me/legacy", response_model=LegacyOut)
def get_my_legacy(account: Account = Depends(current_account), db: Session = Depends(get_db)) -> LegacyOut:
    """Your characters across every Charter, the memories they appear in, and your titles."""
    return build_legacy(db, account)
