from starlette.requests import Request

from app.core.config import normalize_database_url
from app.core.rate_limit import extract_client_ip
from app.db.session import build_engine_kwargs


def test_normalize_database_url_converts_neon_and_render_schemes() -> None:
    assert (
        normalize_database_url("postgres://u:p@ep-test.neon.tech/neondb?sslmode=require")
        == "postgresql+psycopg://u:p@ep-test.neon.tech/neondb?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://u:p@ep-test.neon.tech/neondb?sslmode=require")
        == "postgresql+psycopg://u:p@ep-test.neon.tech/neondb?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@localhost:5432/db")
        == "postgresql+psycopg://u:p@localhost:5432/db"
    )
    assert normalize_database_url("sqlite:///./test.db") == "sqlite:///./test.db"


def test_build_engine_kwargs_enforces_ssl_on_remote_postgres_only() -> None:
    remote_no_ssl = build_engine_kwargs(
        "postgresql+psycopg://u:p@ep-cool-rain.us-east-2.aws.neon.tech/neondb"
    )
    assert remote_no_ssl["pool_pre_ping"] is True
    assert remote_no_ssl["pool_recycle"] == 300
    assert remote_no_ssl["connect_args"]["sslmode"] == "require"
    assert remote_no_ssl["connect_args"]["connect_timeout"] == 10

    remote_with_ssl = build_engine_kwargs(
        "postgresql+psycopg://u:p@ep-cool-rain.us-east-2.aws.neon.tech/neondb?sslmode=verify-full"
    )
    assert "sslmode" not in remote_with_ssl["connect_args"]

    local_pg = build_engine_kwargs(
        "postgresql+psycopg://bridgetalk:pass@localhost:5432/bridgetalk_db"
    )
    assert "sslmode" not in local_pg["connect_args"]


def test_extract_client_ip_prefers_x_forwarded_for() -> None:
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/v1/auth/login",
        "headers": [(b"x-forwarded-for", b"203.0.113.42, 10.0.0.5")],
        "client": ("10.0.0.5", 12345),
    }
    req = Request(scope)
    assert extract_client_ip(req) == "203.0.113.42"
