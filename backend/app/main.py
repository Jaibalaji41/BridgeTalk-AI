from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.rate_limit import RateLimitMiddleware
from app.services.livekit_audio_worker import caption_worker_manager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    for call_id in list(caption_worker_manager._workers.keys()):
        await caption_worker_manager.stop_call(call_id)


def create_application() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "BridgeTalk AI backend API foundation for real-time multilingual voice "
            "and video communication. Handles authentication, RBAC/ownership checks, "
            "user profiles, language preferences (en, ta, hi, te, ml, kn), contacts, "
            "and call session metadata. Live WebRTC/ASR/MT/TTS pipelines are exposed "
            "via modular service interfaces marked PENDING_INTEGRATION."
        ),
        openapi_url="/api/v1/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RateLimitMiddleware)

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return app


app = create_application()
