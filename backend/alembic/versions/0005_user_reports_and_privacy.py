"""Add user_reports table for block and report safety workflows.

Revision ID: 0005_user_reports_and_privacy
Revises: 0004_translated_audio_and_latency
Create Date: 2026-12-20 11:52:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005_user_reports_and_privacy"
down_revision: Union[str, None] = "0004_translated_audio_and_latency"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reporter_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reported_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("call_session_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reason", sa.String(length=64), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "status", sa.String(length=24), nullable=False, server_default="submitted"
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["call_session_id"], ["call_sessions.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["reported_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["reporter_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_user_reports_reporter_id", "user_reports", ["reporter_id"], unique=False
    )
    op.create_index(
        "ix_user_reports_reported_user_id",
        "user_reports",
        ["reported_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_user_reports_reported_user_id", table_name="user_reports")
    op.drop_index("ix_user_reports_reporter_id", table_name="user_reports")
    op.drop_table("user_reports")
