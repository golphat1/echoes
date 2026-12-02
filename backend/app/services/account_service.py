"""Registering, logging in and promoting accounts."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Account
from app.rules.errors import RuleViolation

# A real hash of a random password: used to spend the same time on unknown
# usernames as on wrong passwords, so timing can't reveal who has an account.
_DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")


def register(db: Session, username: str, password: str, role: str = "player") -> Account:
    taken = db.scalar(select(Account.id).where(func.lower(Account.username) == username.lower()))
    if taken is not None:
        raise RuleViolation("username_taken", "That username is already taken.", http_status=409)
    account = Account(username=username, password_hash=hash_password(password), role=role)
    db.add(account)
    db.commit()
    return account


def authenticate(db: Session, username: str, password: str) -> Account:
    account = db.scalar(select(Account).where(func.lower(Account.username) == username.lower()))
    stored = account.password_hash if account else _DUMMY_HASH
    if not verify_password(password, stored) or account is None:
        # One message for both cases: don't tell attackers which usernames exist.
        raise RuleViolation("invalid_credentials", "Wrong username or password.", http_status=401)
    return account


def issue_token(account: Account) -> str:
    return create_access_token(
        account_id=str(account.id),
        role=account.role,
        secret=settings.jwt_secret,
        minutes=settings.access_token_minutes,
    )


def make_facilitator(db: Session, username: str, password: str | None) -> tuple[Account, bool]:
    """Create a facilitator, or promote an existing account. Returns (account, created)."""
    account = db.scalar(select(Account).where(func.lower(Account.username) == username.lower()))
    if account is not None:
        account.role = "facilitator"
        db.commit()
        return account, False
    if not password:
        raise RuleViolation("password_required", "A new facilitator account needs a password.")
    return register(db, username, password, role="facilitator"), True
