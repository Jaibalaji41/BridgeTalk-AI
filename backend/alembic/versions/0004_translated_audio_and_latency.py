"""Add translated audio preferences, voice consent, and pipeline latency fields.

Revision ID: 0004_translated_audio_and_latency
Revises: 0003_realtime_captions_and_consent
Create Date: 2026-12-20 11:38:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0004_translated_audio_and_latency"
down_revision: Union[str, None] = "0003_realtime_captions_and_consent"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "call_participant_states",
        sa.Column(
            "voice_translation_consent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "call_participant_states",
        sa.Column(
            "translated_audio_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "call_participant_states",
        sa.Column(
            "listening_mode",
            sa.String(length=20),
            nullable=False,
            server_default="both",
        ),
    )
    op.add_column(
        "call_participant_states",
        sa.Column(
            "translated_audio_volume",
            sa.Float(),
            nullable=False,
            server_default="1.0",
        ),
    )

    op.add_column(
        "call_transcript_entries",
        sa.Column("translation_latency_ms", sa.Integer(), nullable=True),
    )
    op.add_column(
        "call_transcript_entries",
        sa.Column("tts_first_byte_latency_ms", sa.Integer(), nullable=True),
    )
    op.add_column(
        "call_transcript_entries",
        sa.Column(
            "tts_status",
            sa.String(length=32),
            nullable=False,
            server_default="not_requested",
        ),
    )


def downgrade() -> None:
    op.drop_column("call_transcript_entries", "tts_status")
    op.drop_column("call_transcript_entries", "tts_first_byte_latency_ms")
    op.drop_column("call_transcript_entries", "translation_latency_ms")

    op.drop_column("call_participant_states", "translated_audio_volume")
    op.drop_column("call_participant_states", "listening_mode")
    op.drop_column("call_participant_states", "translated_audio_enabled")
    op.drop_column("call_participant_states", "voice_translation_consent")
