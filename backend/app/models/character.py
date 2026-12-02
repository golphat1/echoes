"""Characters and their inventories.

A character belongs to exactly one Charter (Stage 0 generation rule).
"""
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin
from app.models.world import Charter


class Character(IdMixin, Base):
    __tablename__ = "characters"

    charter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("charters.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    background: Mapped[str] = mapped_column(String(20), nullable=False)
    # Stage 3: a settler may descend from a character of a sealed Charter
    # in the same colony, so returning players continue their family line.
    ancestor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("characters.id"), nullable=True)
    # Stage 6: the account that plays this character. Nullable only because
    # characters created before Stage 6 have no account.
    account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("accounts.id"), nullable=True, index=True)

    charter: Mapped[Charter] = relationship()
    inventory: Mapped[list["InventoryItem"]] = relationship(
        back_populates="character", cascade="all, delete-orphan"
    )


class InventoryItem(IdMixin, Base):
    """One row per (character, resource). Quantity can never go negative:
    the rules check first, and the database constraint is a second safety net.
    """

    __tablename__ = "inventory_items"
    __table_args__ = (
        UniqueConstraint("character_id", "resource", name="uq_inventory_character_resource"),
        CheckConstraint("quantity >= 0", name="ck_inventory_quantity_non_negative"),
    )

    character_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("characters.id"), nullable=False)
    resource: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    character: Mapped[Character] = relationship(back_populates="inventory")
