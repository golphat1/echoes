"""Charter sealing and inheritance: charter_snapshots, inherited_conditions,
characters.ancestor_id.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-02
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "charter_snapshots",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False, unique=True),
        sa.Column("colony_id", sa.Uuid(), sa.ForeignKey("colonies.id"), nullable=False),
        sa.Column("colony_state", sa.JSON(), nullable=False),
        sa.Column("structures", sa.JSON(), nullable=False),
        sa.Column("settler_count", sa.Integer(), nullable=False),
        sa.Column("seed_count", sa.Integer(), nullable=False),
    )

    op.create_table(
        "inherited_conditions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("from_charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("condition_type", sa.String(40), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("source_seed_id", sa.Uuid(), sa.ForeignKey("memory_seeds.id"), nullable=True),
    )
    op.create_index("ix_inherited_conditions_charter_id", "inherited_conditions", ["charter_id"])

    op.add_column("characters", sa.Column("ancestor_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_characters_ancestor_id", "characters", "characters", ["ancestor_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_characters_ancestor_id", "characters", type_="foreignkey")
    op.drop_column("characters", "ancestor_id")
    op.drop_index("ix_inherited_conditions_charter_id", table_name="inherited_conditions")
    op.drop_table("inherited_conditions")
    op.drop_table("charter_snapshots")
