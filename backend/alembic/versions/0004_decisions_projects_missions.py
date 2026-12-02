"""Decisions, votes, projects, contributions, missions; memory_seeds.structure_id.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-02
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _base() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "decisions",
        *_base(),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("decision_key", sa.String(30), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("result", sa.String(20), nullable=True),
        sa.Column("counts", sa.JSON(), nullable=False),
        sa.Column("applied_effects", sa.JSON(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("charter_id", "decision_key", name="uq_decision_charter_key"),
    )

    op.create_table(
        "votes",
        *_base(),
        sa.Column("decision_id", sa.Uuid(), sa.ForeignKey("decisions.id"), nullable=False),
        sa.Column("character_id", sa.Uuid(), sa.ForeignKey("characters.id"), nullable=False),
        sa.Column("option", sa.String(20), nullable=False),
        sa.UniqueConstraint("decision_id", "character_id", name="uq_vote_decision_character"),
    )
    op.create_index("ix_votes_decision_id", "votes", ["decision_id"])

    op.create_table(
        "projects",
        *_base(),
        sa.Column("colony_id", sa.Uuid(), sa.ForeignKey("colonies.id"), nullable=False),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("started_by_character_id", sa.Uuid(), sa.ForeignKey("characters.id"), nullable=False),
        sa.Column("structure_type", sa.String(30), nullable=False),
        sa.Column("cost", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("structure_id", sa.Uuid(), sa.ForeignKey("structures.id"), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_projects_colony_id", "projects", ["colony_id"])

    op.create_table(
        "project_contributions",
        *_base(),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("character_id", sa.Uuid(), sa.ForeignKey("characters.id"), nullable=False),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("resource", sa.String(20), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
    )
    op.create_index("ix_project_contributions_project_id", "project_contributions", ["project_id"])

    op.create_table(
        "missions",
        *_base(),
        sa.Column("charter_id", sa.Uuid(), sa.ForeignKey("charters.id"), nullable=False),
        sa.Column("mission_type", sa.String(30), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("target", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_character_id", sa.Uuid(), sa.ForeignKey("characters.id"), nullable=True),
        sa.Column("completed_event_id", sa.Uuid(), sa.ForeignKey("world_events.id"), nullable=True),
    )
    op.create_index("ix_missions_charter_id", "missions", ["charter_id"])

    op.add_column("memory_seeds", sa.Column("structure_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_memory_seeds_structure_id", "memory_seeds", "structures", ["structure_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_memory_seeds_structure_id", "memory_seeds", type_="foreignkey")
    op.drop_column("memory_seeds", "structure_id")
    op.drop_index("ix_missions_charter_id", table_name="missions")
    op.drop_table("missions")
    op.drop_index("ix_project_contributions_project_id", table_name="project_contributions")
    op.drop_table("project_contributions")
    op.drop_index("ix_projects_colony_id", table_name="projects")
    op.drop_table("projects")
    op.drop_index("ix_votes_decision_id", table_name="votes")
    op.drop_table("votes")
    op.drop_table("decisions")
