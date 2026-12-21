from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory


def _build_alembic_config() -> Config:
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://bridgetalk:pass@localhost:5432/bridgetalk_db",
    )
    return alembic_cfg


def test_alembic_offline_sql_generation(capsys) -> None:
    """Verify Alembic migrations compile cleanly to PostgreSQL SQL with VARCHAR(128) versions."""
    alembic_cfg = _build_alembic_config()

    command.upgrade(alembic_cfg, "head", sql=True)
    captured = capsys.readouterr()
    assert "CREATE TABLE alembic_version" in captured.out
    assert "version_num VARCHAR(128) NOT NULL" in captured.out
    assert "CREATE TABLE languages" in captured.out
    assert "CREATE TABLE users" in captured.out
    assert "CREATE TABLE user_language_preferences" in captured.out
    assert "CREATE TABLE contacts" in captured.out
    assert "CREATE TABLE call_sessions" in captured.out
    assert "CREATE TABLE call_transcript_entries" in captured.out
    assert "CREATE TABLE revoked_tokens" in captured.out
    assert "INSERT INTO languages" in captured.out
    assert "ADD COLUMN expo_push_token" in captured.out
    assert "ADD COLUMN livekit_room_name" in captured.out
    assert "CREATE TABLE call_participant_states" in captured.out
    assert "uq_call_speaker_utterance" in captured.out
    assert "ADD COLUMN voice_translation_consent" in captured.out
    assert "ADD COLUMN tts_first_byte_latency_ms" in captured.out
    assert "CREATE TABLE user_reports" in captured.out


def test_alembic_revision_chain_and_length_bounds() -> None:
    """Verify a single linear Alembic head and that all revision IDs fit within 128 chars."""
    alembic_cfg = _build_alembic_config()
    script = ScriptDirectory.from_config(alembic_cfg)

    heads = script.get_heads()
    assert heads == ["0005_user_reports_and_privacy"]

    revisions = list(script.walk_revisions(base="base", head="heads"))
    expected_order = [
        "0005_user_reports_and_privacy",
        "0004_translated_audio_and_latency",
        "0003_realtime_captions_and_consent",
        "0002_livekit_calling_and_push_tokens",
        "0001_initial_schema",
    ]
    assert [rev.revision for rev in revisions] == expected_order
    assert all(len(rev.revision) <= 128 for rev in revisions)
    assert len("0002_livekit_calling_and_push_tokens") == 36
