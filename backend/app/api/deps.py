"""Security dependencies shared by the routers.

Add one of these to an endpoint's parameters to protect it:

    account: Account = Depends(current_account)        # any logged-in player
    account: Account = Depends(require_facilitator)    # facilitators only

HTTPBearer adds an "Authorize" button to /docs where you paste a token.
"""
import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import TokenError, decode_access_token
from app.models import Account
from app.rules.errors import RuleViolation

# auto_error=False: we raise our own errors, in the game's error format.
bearer = HTTPBearer(auto_error=False)


def current_account(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Account:
    if credentials is None:
        raise RuleViolation("not_authenticated", "Log in first: send 'Authorization: Bearer <token>'.",
                            http_status=401)
    try:
        claims = decode_access_token(credentials.credentials, secret=settings.jwt_secret)
        account_id = uuid.UUID(claims["sub"])
    except (TokenError, ValueError) as exc:
        raise RuleViolation("invalid_token", str(exc) or "Invalid token.", http_status=401) from exc

    account = db.get(Account, account_id)
    if account is None:
        raise RuleViolation("invalid_token", "This account no longer exists.", http_status=401)
    return account


def require_facilitator(account: Account = Depends(current_account)) -> Account:
    # The role is read from the database, not trusted from the token, so a
    # demoted facilitator loses power immediately.
    if not account.is_facilitator:
        raise RuleViolation("facilitator_only", "Only a facilitator can do this.", http_status=403)
    return account
