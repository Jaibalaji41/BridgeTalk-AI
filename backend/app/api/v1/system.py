from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import check_database_connection, get_db
from app.schemas.common import (
    CapabilitiesResponse,
    HealthResponse,
    IntegrationSubsystemStatus,
)
from app.services.language_catalog import INITIAL_LANGUAGES
from app.services.translation_interface import get_system_capabilities

router = APIRouter(tags=["System & Capabilities"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Check API responsiveness and database connectivity."""
    settings = get_settings()
    ok, _detail = check_database_connection(db)
    db_status = "connected" if ok else "unreachable"

    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        database=db_status,
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/integrations/capabilities",
    response_model=CapabilitiesResponse,
    summary="Inspect BridgeTalk AI subsystem integration readiness",
)
def integration_capabilities() -> CapabilitiesResponse:
    """Explicitly report which subsystems are READY vs PENDING_INTEGRATION."""
    settings = get_settings()
    subsystems = [
        IntegrationSubsystemStatus(
            name=cap.name,
            status=cap.status,
            provider=cap.provider,
            notes=cap.notes,
        )
        for cap in get_system_capabilities()
    ]
    return CapabilitiesResponse(
        environment=settings.ENVIRONMENT,
        supported_languages=[lang["code"] for lang in INITIAL_LANGUAGES],
        subsystems=subsystems,
    )
