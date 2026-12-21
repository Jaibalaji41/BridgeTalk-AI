"""Add LiveKit room fields, call signaling timestamps, and user push tokens.

Revision ID: 0002_livekit_calling_and_push_tokens
Revises: 0001_initial_schema
Create Date: 2026-12-20 11:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_livekit_calling_and_push_tokens"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("expo_push_token", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("push_platform", sa.String(length=20), nullable=True),
    )

    op.add_column(
        "call_sessions",
        sa.Column(
            "media_provider",
            sa.String(length=32),
            nullable=False,
            server_default="livekit",
        ),
    )
    op.add_column(
        "call_sessions",
        sa.Column(
            "translation_status",
            sa.String(length=32),
            nullable=False,
            server_default="PENDING_INTEGRATION",
        ),
    )
    op.add_column(
        "call_sessions",
        sa.Column("livekit_room_name", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "call_sessions",
        sa.Column("ring_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "call_sessions",
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "call_sessions",
        sa.Column("ended_reason", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_call_sessions_livekit_room_name",
        "call_sessions",
        ["livekit_room_name"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_call_sessions_livekit_room_name", table_name="call_sessions")
    op.drop_column("call_sessions", "ended_reason")
    op.drop_column("call_sessions", "accepted_at")
    op.drop_column("call_sessions", "ring_expires_at")
    op.drop_column("call_sessions", "livekit_room_name")
    op.drop_column("call_sessions", "translation_status")
    op.drop_column("call_sessions", "media_provider")
    op.drop_column("users", "push_platform")
    op.drop_column("users", "expo_push_token")
