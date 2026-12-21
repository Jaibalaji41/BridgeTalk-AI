from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.rate_limit import rate_limiter
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.language import UserLanguagePreference
from app.models.user import User
from app.services.language_catalog import ensure_languages_seeded


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    session = TestingSessionLocal()
    ensure_languages_seeded(session)
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def create_user_with_token(
    client: TestClient,
    email: str,
    username: str,
    full_name: str,
    spoken_language_code: str = "en",
) -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "username": username,
            "full_name": full_name,
            "password": "Password123!",
            "spoken_language_code": spoken_language_code,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_admin_user(db_session: Session) -> User:
    admin = User(
        email="admin-test@bridgetalk.ai",
        username="admin_test",
        full_name="Admin Test",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        onboarding_completed=True,
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(
        UserLanguagePreference(
            user_id=admin.id,
            spoken_language_code="en",
            preferred_caption_language_code="en",
            preferred_voice_output_language_code="en",
        )
    )
    db_session.commit()
    db_session.refresh(admin)
    return admin
