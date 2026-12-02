"""Shared base class and columns for every table."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """All timestamps are stored in UTC (Stage 0 rule)."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class IdMixin:
    """UUID primary key + creation time.

    `Uuid` is SQLAlchemy's portable type: a native UUID column in PostgreSQL,
    a 32-character string in SQLite (which the tests use).
    """

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
