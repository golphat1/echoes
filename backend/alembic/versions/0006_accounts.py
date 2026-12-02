"""Accounts and roles: accounts table, characters.account_id.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-02
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("username", sa.String(30), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(200), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="player"),
    )

    op.add_column("characters", sa.Column("account_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_characters_account_id", "characters", "accounts", ["account_id"], ["id"])
    op.create_index("ix_characters_account_id", "characters", ["account_id"])


def downgrade() -> None:
    op.drop_index("ix_characters_account_id", table_name="characters")
    op.drop_constraint("fk_characters_account_id", "characters", type_="foreignkey")
    op.drop_column("characters", "account_id")
    op.drop_table("accounts")
