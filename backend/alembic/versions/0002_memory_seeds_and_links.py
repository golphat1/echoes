"""Memory Engine tables: memory_seeds and memory_links.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-02
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "memory_seeds",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("colony_id", sa.Uuid(), sa.ForeignKey("colonies.id"), nullable=False),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("source_event_id", sa.Uuid(), sa.ForeignKey("world_events.id"), nullable=True),
        sa.Column("seed_type", sa.String(40), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("significance", sa.Integer(), nullable=False),
        sa.Column("factors", sa.JSON(), nullable=False),
        sa.Column("participants", sa.JSON(), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("visibility", sa.String(20), nullable=False),
    )
    op.create_index("ix_memory_seeds_colony_type", "memory_seeds", ["colony_id", "seed_type"])
    op.create_index("ix_memory_seeds_source_event_id", "memory_seeds", ["source_event_id"])

    op.create_table(
        "memory_links",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("from_seed_id", sa.Uuid(), sa.ForeignKey("memory_seeds.id"), nullable=False),
        sa.Column("to_seed_id", sa.Uuid(), sa.ForeignKey("memory_seeds.id"), nullable=False),
        sa.Column("link_type", sa.String(20), nullable=False),
        sa.UniqueConstraint("from_seed_id", "to_seed_id", "link_type", name="uq_memory_link"),
        sa.CheckConstraint("from_seed_id <> to_seed_id", name="ck_memory_link_not_self"),
    )
    op.create_index("ix_memory_links_from_seed_id", "memory_links", ["from_seed_id"])
    op.create_index("ix_memory_links_to_seed_id", "memory_links", ["to_seed_id"])


def downgrade() -> None:
    op.drop_index("ix_memory_links_to_seed_id", table_name="memory_links")
    op.drop_index("ix_memory_links_from_seed_id", table_name="memory_links")
    op.drop_table("memory_links")
    op.drop_index("ix_memory_seeds_source_event_id", table_name="memory_seeds")
    op.drop_index("ix_memory_seeds_colony_type", table_name="memory_seeds")
    op.drop_table("memory_seeds")
