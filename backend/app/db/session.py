from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_LOCAL_PG_HOSTS = {"", "localhost", "127.0.0.1", "::1", "postgres"}


def build_engine_kwargs(database_url: str) -> dict:
    """Build SQLAlchemy engine kwargs with Neon/cloud PostgreSQL SSL & pool resilience."""
    kwargs: dict = {"pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        return kwargs

    if database_url.startswith("postgresql"):
        connect_args: dict = {"connect_timeout": 10}
        try:
            parsed = make_url(database_url)
            host = (parsed.host or "").strip().lower()
            has_sslmode = "sslmode" in parsed.query
            if host not in _LOCAL_PG_HOSTS and not has_sslmode:
                connect_args["sslmode"] = "require"
        except Exception:
            pass
        kwargs["connect_args"] = connect_args
        kwargs["pool_recycle"] = 300

    return kwargs


settings = get_settings()
engine = create_engine(settings.DATABASE_URL, **build_engine_kwargs(settings.DATABASE_URL))
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy database session and close it after request completion."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def mask_database_url(database_url: str) -> str:
    """Return a sanitized database URL safe for logs and diagnostic output."""
    try:
        parsed = make_url(database_url)
        return parsed.render_as_string(hide_password=True)
    except Exception:
        return "<invalid-database-url>"


def check_database_connection(db: Session | None = None) -> tuple[bool, str]:
    """Verify live database connectivity without exposing credentials."""
    owns_session = db is None
    session = db or SessionLocal()
    try:
        session.execute(text("SELECT 1"))
        return True, "Database connection succeeded (SELECT 1)."
    except SQLAlchemyError as exc:
        return False, f"Database connection failed: {exc.__class__.__name__}"
    except Exception as exc:
        return False, f"Database connection error: {exc.__class__.__name__}"
    finally:
        if owns_session:
            session.close()
