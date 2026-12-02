"""Create a facilitator account, or promote an existing account.

Usage (from the backend folder, venv active):

    python -m app.scripts.create_facilitator <username> <password>
    python -m app.scripts.create_facilitator <existing_username>      # promote

Facilitators can't be created through the API: anyone could call it.
This script needs direct access to the server and its database.
"""
import sys

from app.core.database import SessionLocal
from app.rules.errors import RuleViolation
from app.services.account_service import make_facilitator


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    username = argv[1]
    password = argv[2] if len(argv) == 3 else None
    if password is not None and len(password) < 8:
        print("Password must be at least 8 characters.")
        return 2

    with SessionLocal() as db:
        try:
            account, created = make_facilitator(db, username, password)
        except RuleViolation as exc:
            print(exc.message)
            return 1
    print(f"{'Created' if created else 'Promoted'} facilitator '{account.username}' ({account.id}).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
