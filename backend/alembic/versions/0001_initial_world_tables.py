"""Initial world tables: worlds, colonies, charters, characters, inventory,
structures, world_events.

Revision ID: 0001
Revises:
Create Date: 2026-12-02
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _id_and_created() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "worlds",
        *_id_and_created(),
        sa.Column("name", sa.String(80), nullable=False, unique=True),
    )

    op.create_table(
        "colonies",
        *_id_and_created(),
        sa.Column("world_id", sa.Uuid(), sa.ForeignKey("worlds.id"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(20), nullable=False),
        sa.Column("water_supply", sa.Integer(), nullable=False),
        sa.Column("water_demand", sa.Integer(), nullable=False),
        sa.Column("water_storage", sa.Integer(), nullable=False),
        sa.Column("food_stock", sa.Integer(), nullable=False),
        sa.Column("food_production", sa.Integer(), nullable=False),
        sa.Column("river_health", sa.Integer(), nullable=False),
        sa.Column("river_health_drift", sa.Integer(), nullable=False),
    )

    op.create_table(
        "charters",
        *_id_and_created(),
        sa.Column("colony_id", sa.Uuid(), sa.ForeignKey("colonies.id"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("metal_salvaged", sa.Integer(), nullable=False),
        sa.Column("unlocks", sa.JSON(), nullable=False),
        sa.Column("sealed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("colony_id", "number", name="uq_charter_colony_number"),
    )

    op.create_table(
        "characters",
        *_id_and_created(),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("background", sa.String(20), nullable=False),
    )

    op.create_table(
        "inventory_items",
        *_id_and_created(),
        sa.Column("character_id", sa.Uuid(), sa.ForeignKey("characters.id"), nullable=False),
        sa.Column("resource", sa.String(20), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.UniqueConstraint("character_id", "resource", name="uq_inventory_character_resource"),
        sa.CheckConstraint("quantity >= 0", name="ck_inventory_quantity_non_negative"),
    )

    op.create_table(
        "structures",
        *_id_and_created(),
        sa.Column("colony_id", sa.Uuid(), sa.ForeignKey("colonies.id"), nullable=False),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("built_by_character_id", sa.Uuid(), sa.ForeignKey("characters.id"), nullable=False),
        sa.Column("structure_type", sa.String(30), nullable=False),
        sa.Column("condition", sa.Integer(), nullable=False),
    )
    op.create_index("ix_structures_colony_id", "structures", ["colony_id"])

    op.create_table(
        "world_events",
        *_id_and_created(),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("character_id", sa.Uuid(), sa.ForeignKey("characters.id"), nullable=False),
        sa.Column("client_command_id", sa.Uuid(), nullable=False),
        sa.Column("command_type", sa.String(30), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("effects", sa.JSON(), nullable=False),
        sa.UniqueConstraint("character_id", "client_command_id", name="uq_event_character_command"),
    )
    op.create_index("ix_world_events_charter_type", "world_events", ["charter_id", "command_type"])


def downgrade() -> None:
    op.drop_index("ix_world_events_charter_type", table_name="world_events")
    op.drop_table("world_events")
    op.drop_index("ix_structures_colony_id", table_name="structures")
    op.drop_table("structures")
    op.drop_table("inventory_items")
    op.drop_table("characters")
    op.drop_table("charters")
    op.drop_table("colonies")
    op.drop_table("worlds")
