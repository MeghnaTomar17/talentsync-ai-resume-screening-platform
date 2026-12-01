"""persist validated AI feedback and career roadmap generations

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "saved_ai_artifacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("analysis_id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("progress", sa.JSON(), nullable=False),
        sa.Column("schema_version", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('roadmap', 'resume_feedback')", name="ck_saved_ai_artifact_kind"),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_saved_ai_owner_kind_created", "saved_ai_artifacts",
                    ["owner_id", "kind", "created_at"])
    op.create_index("ix_saved_ai_analysis_kind_created", "saved_ai_artifacts",
                    ["analysis_id", "kind", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_saved_ai_analysis_kind_created", table_name="saved_ai_artifacts")
    op.drop_index("ix_saved_ai_owner_kind_created", table_name="saved_ai_artifacts")
    op.drop_table("saved_ai_artifacts")
