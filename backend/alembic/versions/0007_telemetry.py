"""Playtest telemetry: telemetry_events.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-02
"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "telemetry_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("character_id", sa.Uuid(), sa.ForeignKey("characters.id"), nullable=True),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=True),
        sa.Column("event_type", sa.String(30), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.create_index("ix_telemetry_charter_type", "telemetry_events", ["charter_id", "event_type"])


def downgrade() -> None:
    op.drop_index("ix_telemetry_charter_type", table_name="telemetry_events")
    op.drop_table("telemetry_events")
