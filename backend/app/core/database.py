"""Database engine and session handling.

Synchronous SQLAlchemy 2.0 is used on purpose: it is simpler to reason about
while learning, and FastAPI runs sync endpoints in a thread pool automatically.
"""
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)

# expire_on_commit=False lets us read attributes of objects after commit
# (for building responses) without triggering extra queries.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
