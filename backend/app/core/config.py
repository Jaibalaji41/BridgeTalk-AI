from functools import lru_cache
from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(database_url: str) -> str:
    """Normalize Neon/Render postgres:// or postgresql:// URLs to psycopg v3."""
    trimmed = database_url.strip()
    if trimmed.startswith("postgres://"):
        return "postgresql+psycopg://" + trimmed[len("postgres://") :]
    if trimmed.startswith("postgresql://"):
        return "postgresql+psycopg://" + trimmed[len("postgresql://") :]
    return trimmed


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    APP_NAME: str = "BridgeTalk AI API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str = (
        "postgresql+psycopg://bridgetalk:bridgetalk_dev_password@localhost:5432/bridgetalk_db"
    )

    SECRET_KEY: str = ""
    JWT_SECRET_KEY: str = "dev-secret-change-in-production-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH_PER_MINUTE: int = 20
    RATE_LIMIT_API_PER_MINUTE: int = 120
    PROVIDER_TIMEOUT_SECONDS: float = 8.0

    @model_validator(mode="after")
    def _sync_secret_key(self) -> "Settings":
        # Normalize cloud Postgres schemes for SQLAlchemy + psycopg v3
        self.DATABASE_URL = normalize_database_url(self.DATABASE_URL)
        # Prefer explicit SECRET_KEY when provided; fall back to JWT_SECRET_KEY
        if self.SECRET_KEY.strip():
            self.JWT_SECRET_KEY = self.SECRET_KEY.strip()
        else:
            self.SECRET_KEY = self.JWT_SECRET_KEY
        return self

    CORS_ORIGINS: List[str] = [
        "http://localhost:8081",
        "http://localhost:19006",
        "http://localhost:3000",
    ]

    LIVEKIT_URL: str = ""
    LIVEKIT_API_KEY: str = ""
    LIVEKIT_API_SECRET: str = ""
    LIVEKIT_TOKEN_TTL_SECONDS: int = 900
    CALL_RING_TIMEOUT_SECONDS: int = 45
    EXPO_PUSH_ACCESS_TOKEN: str = ""

    # Streaming Speech Recognition & Translation Providers (kept strictly on backend)
    ASR_PROVIDER: str = "sarvam"
    TRANSLATION_PROVIDER: str = "sarvam"

    SARVAM_API_KEY: str = ""
    SARVAM_STT_WS_URL: str = "wss://api.sarvam.ai/speech-to-text-realtime/ws"
    SARVAM_STT_MODEL: str = "saaras:v4"
    SARVAM_TRANSLATE_URL: str = "https://api.sarvam.ai/translate"
    SARVAM_TRANSLATE_MODEL: str = "mayura:v1"
    TTS_PROVIDER: str = "sarvam"
    SARVAM_TTS_WS_URL: str = "wss://api.sarvam.ai/text-to-speech/ws"
    SARVAM_TTS_MODEL: str = "bulbul:v4-flash"

    DEEPGRAM_API_KEY: str = ""
    DEEPGRAM_STT_WS_URL: str = "wss://api.deepgram.com/v1/listen"
    DEEPGRAM_STT_MODEL: str = "nova-3"

    GOOGLE_TRANSLATE_API_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


_PLACEHOLDER_PREFIXES = (
    "your_",
    "your-",
    "replace-with",
    "change-this",
    "dev-secret-",
    "wss://your-project.",
    "http://localhost:8000",
)


def is_configured_value(value: str | None) -> bool:
    """Return True only when a setting is non-empty and not an example template placeholder."""
    if not value:
        return False
    normalized = value.strip().lower()
    if not normalized:
        return False
    return not any(normalized.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)
