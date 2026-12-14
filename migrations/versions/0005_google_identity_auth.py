"""Add passwordless Google identities without changing existing accounts.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("password_hash", existing_type=sa.String(length=255), nullable=True)
    op.add_column(
        "user_sessions",
        sa.Column("auth_method", sa.String(length=20), server_default="password", nullable=False),
    )
    op.create_table(
        "google_identities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("linked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("subject", name="uq_google_identities_subject"),
        sa.UniqueConstraint("user_id", name="uq_google_identities_user"),
    )
    op.create_table(
        "google_oauth_pending",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("subject"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("token_hash"),
    )
    with op.batch_alter_table("user_sessions") as batch_op:
        batch_op.alter_column("auth_method", server_default=None)


def downgrade() -> None:
    connection = op.get_bind()
    has_passwordless_accounts = connection.execute(
        sa.text("SELECT 1 FROM users WHERE password_hash IS NULL LIMIT 1")
    ).first()
    if has_passwordless_accounts:
        raise RuntimeError(
            "Cannot downgrade Google identity auth while passwordless accounts exist; "
            "link a password before downgrading."
        )
    op.drop_table("google_oauth_pending")
    op.drop_table("google_identities")
    op.drop_column("user_sessions", "auth_method")
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("password_hash", existing_type=sa.String(length=255), nullable=False)
