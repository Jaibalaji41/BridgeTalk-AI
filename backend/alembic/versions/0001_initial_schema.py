"""Initial BridgeTalk AI schema and supported language catalog.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-20 10:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "languages",
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("native_name", sa.String(length=64), nullable=False),
        sa.Column("script", sa.String(length=64), nullable=False),
        sa.Column("region_hint", sa.String(length=64), nullable=True),
        sa.Column("is_asr_supported", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_tts_supported", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint("code"),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="user"),
        sa.Column("avatar_url", sa.String(length=500), nullable=True),
        sa.Column("bio", sa.String(length=280), nullable=True),
        sa.Column("status_message", sa.String(length=120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "onboarding_completed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "user_language_preferences",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("spoken_language_code", sa.String(length=10), nullable=False),
        sa.Column("preferred_caption_language_code", sa.String(length=10), nullable=False),
        sa.Column(
            "preferred_voice_output_language_code", sa.String(length=10), nullable=False
        ),
        sa.Column(
            "voice_gender_preference",
            sa.String(length=20),
            nullable=False,
            server_default="neutral",
        ),
        sa.Column(
            "auto_play_translated_audio",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "show_original_captions",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["preferred_caption_language_code"], ["languages.code"]
        ),
        sa.ForeignKeyConstraint(["spoken_language_code"], ["languages.code"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["preferred_voice_output_language_code"], ["languages.code"]
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "contacts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("contact_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("nickname", sa.String(length=120), nullable=True),
        sa.Column("is_favorite", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_blocked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["contact_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_id", "contact_user_id", name="uq_owner_contact_user"),
    )
    op.create_index("ix_contacts_owner_id", "contacts", ["owner_id"], unique=False)
    op.create_index(
        "ix_contacts_contact_user_id", "contacts", ["contact_user_id"], unique=False
    )

    op.create_table(
        "call_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("caller_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("callee_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("call_type", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("caller_language_code", sa.String(length=10), nullable=False),
        sa.Column("callee_language_code", sa.String(length=10), nullable=False),
        sa.Column("translation_mode", sa.String(length=32), nullable=False),
        sa.Column(
            "integration_status",
            sa.String(length=32),
            nullable=False,
            server_default="PENDING_INTEGRATION",
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["callee_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["callee_language_code"], ["languages.code"]),
        sa.ForeignKeyConstraint(["caller_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["caller_language_code"], ["languages.code"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_call_sessions_caller_id", "call_sessions", ["caller_id"], unique=False
    )
    op.create_index(
        "ix_call_sessions_callee_id", "call_sessions", ["callee_id"], unique=False
    )

    op.create_table(
        "call_transcript_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("call_session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("speaker_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_language_code", sa.String(length=10), nullable=False),
        sa.Column("target_language_code", sa.String(length=10), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("translated_text", sa.Text(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["call_session_id"], ["call_sessions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["source_language_code"], ["languages.code"]),
        sa.ForeignKeyConstraint(["speaker_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_language_code"], ["languages.code"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_call_transcript_entries_call_session_id",
        "call_transcript_entries",
        ["call_session_id"],
        unique=False,
    )

    op.create_table(
        "revoked_tokens",
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("jti"),
    )
    op.create_index(
        "ix_revoked_tokens_user_id", "revoked_tokens", ["user_id"], unique=False
    )

    languages_table = sa.table(
        "languages",
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("native_name", sa.String),
        sa.column("script", sa.String),
        sa.column("region_hint", sa.String),
        sa.column("is_asr_supported", sa.Boolean),
        sa.column("is_tts_supported", sa.Boolean),
        sa.column("is_active", sa.Boolean),
    )
    op.bulk_insert(
        languages_table,
        [
            {
                "code": "en",
                "name": "English",
                "native_name": "English",
                "script": "Latin",
                "region_hint": "Global",
                "is_asr_supported": True,
                "is_tts_supported": True,
                "is_active": True,
            },
            {
                "code": "ta",
                "name": "Tamil",
                "native_name": "தமிழ்",
                "script": "Tamil",
                "region_hint": "Tamil Nadu / Sri Lanka / Singapore",
                "is_asr_supported": True,
                "is_tts_supported": True,
                "is_active": True,
            },
            {
                "code": "hi",
                "name": "Hindi",
                "native_name": "हिन्दी",
                "script": "Devanagari",
                "region_hint": "India",
                "is_asr_supported": True,
                "is_tts_supported": True,
                "is_active": True,
            },
            {
                "code": "te",
                "name": "Telugu",
                "native_name": "తెలుగు",
                "script": "Telugu",
                "region_hint": "Andhra Pradesh / Telangana",
                "is_asr_supported": True,
                "is_tts_supported": True,
                "is_active": True,
            },
            {
                "code": "ml",
                "name": "Malayalam",
                "native_name": "മലയാളം",
                "script": "Malayalam",
                "region_hint": "Kerala",
                "is_asr_supported": True,
                "is_tts_supported": True,
                "is_active": True,
            },
            {
                "code": "kn",
                "name": "Kannada",
                "native_name": "ಕನ್ನಡ",
                "script": "Kannada",
                "region_hint": "Karnataka",
                "is_asr_supported": True,
                "is_tts_supported": True,
                "is_active": True,
            },
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_revoked_tokens_user_id", table_name="revoked_tokens")
    op.drop_table("revoked_tokens")
    op.drop_index(
        "ix_call_transcript_entries_call_session_id",
        table_name="call_transcript_entries",
    )
    op.drop_table("call_transcript_entries")
    op.drop_index("ix_call_sessions_callee_id", table_name="call_sessions")
    op.drop_index("ix_call_sessions_caller_id", table_name="call_sessions")
    op.drop_table("call_sessions")
    op.drop_index("ix_contacts_contact_user_id", table_name="contacts")
    op.drop_index("ix_contacts_owner_id", table_name="contacts")
    op.drop_table("contacts")
    op.drop_table("user_language_preferences")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    op.drop_table("languages")
