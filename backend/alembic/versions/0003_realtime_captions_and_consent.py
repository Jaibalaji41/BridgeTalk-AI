"""Add per-call participant consent/language state and transcript deduplication fields.

Revision ID: 0003_realtime_captions_and_consent
Revises: 0002_livekit_calling_and_push_tokens
Create Date: 2026-12-20 11:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0003_realtime_captions_and_consent"
down_revision: Union[str, None] = "0002_livekit_calling_and_push_tokens"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "call_participant_states",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("call_session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "speech_processing_consent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("consent_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "spoken_language_code",
            sa.String(length=10),
            nullable=False,
            server_default="en",
        ),
        sa.Column(
            "caption_target_language_code",
            sa.String(length=10),
            nullable=False,
            server_default="en",
        ),
        sa.Column(
            "captions_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["call_session_id"], ["call_sessions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["caption_target_language_code"], ["languages.code"]
        ),
        sa.ForeignKeyConstraint(["spoken_language_code"], ["languages.code"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "call_session_id", "user_id", name="uq_call_participant_state"
        ),
    )
    op.create_index(
        "ix_call_participant_states_call_session_id",
        "call_participant_states",
        ["call_session_id"],
        unique=False,
    )
    op.create_index(
        "ix_call_participant_states_user_id",
        "call_participant_states",
        ["user_id"],
        unique=False,
    )

    op.add_column(
        "call_transcript_entries",
        sa.Column("utterance_id", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "call_transcript_entries",
        sa.Column("sequence_number", sa.Integer(), nullable=True),
    )
    op.add_column(
        "call_transcript_entries",
        sa.Column("is_final", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "call_transcript_entries",
        sa.Column(
            "translation_status",
            sa.String(length=32),
            nullable=False,
            server_default="completed",
        ),
    )
    op.add_column(
        "call_transcript_entries",
        sa.Column("provider_name", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_call_transcript_entries_utterance_id",
        "call_transcript_entries",
        ["utterance_id"],
        unique=False,
    )
    op.create_unique_constraint(
        "uq_call_speaker_utterance",
        "call_transcript_entries",
        ["call_session_id", "speaker_id", "utterance_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_call_speaker_utterance", "call_transcript_entries", type_="unique"
    )
    op.drop_index(
        "ix_call_transcript_entries_utterance_id",
        table_name="call_transcript_entries",
    )
    op.drop_column("call_transcript_entries", "provider_name")
    op.drop_column("call_transcript_entries", "translation_status")
    op.drop_column("call_transcript_entries", "is_final")
    op.drop_column("call_transcript_entries", "sequence_number")
    op.drop_column("call_transcript_entries", "utterance_id")

    op.drop_index(
        "ix_call_participant_states_user_id",
        table_name="call_participant_states",
    )
    op.drop_index(
        "ix_call_participant_states_call_session_id",
        table_name="call_participant_states",
    )
    op.drop_table("call_participant_states")
