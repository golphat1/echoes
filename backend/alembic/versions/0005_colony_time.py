"""Time passes: colonies.water_stored and colonies.water_secure_days.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-02
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # server_default fills existing colony rows with 0, so NOT NULL is safe.
    op.add_column("colonies", sa.Column("water_stored", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("colonies", sa.Column("water_secure_days", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("colonies", "water_secure_days")
    op.drop_column("colonies", "water_stored")
