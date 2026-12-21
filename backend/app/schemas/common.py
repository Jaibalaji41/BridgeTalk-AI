from datetime import datetime
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    database: str
    timestamp: datetime


class IntegrationSubsystemStatus(BaseModel):
    name: str
    status: str  # READY | PENDING_INTEGRATION
    provider: str
    notes: str


class CapabilitiesResponse(BaseModel):
    environment: str
    supported_languages: list[str]
    subsystems: list[IntegrationSubsystemStatus]
