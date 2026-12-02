"""Player accounts (Stage 6).

role:
  player      -> plays characters, one per Charter
  facilitator -> runs playtests: seals Charters, closes votes, advances time.
                 Facilitators may also run several characters in one Charter
                 (useful for demos and for filling a small playtest).
"""
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin

ROLES = ("player", "facilitator")


class Account(IdMixin, Base):
    __tablename__ = "accounts"

    username: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="player", nullable=False)

    @property
    def is_facilitator(self) -> bool:
        return self.role == "facilitator"
