from collections import defaultdict, deque
import threading
import time

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP and route bucket."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = InMemoryRateLimiter()


def extract_client_ip(request: Request) -> str:
    """Resolve client IP behind reverse proxies (Render X-Forwarded-For) with direct fallback."""
    forwarded_for = request.headers.get("x-forwarded-for", "").strip()
    if forwarded_for:
        first_hop = forwarded_for.split(",")[0].strip()
        if first_hop:
            return first_hop
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Applies per-IP rate limits on auth and general API endpoints."""

    async def dispatch(self, request: Request, call_next) -> Response:
        settings = get_settings()
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)

        path = request.url.path
        if not path.startswith("/api/"):
            return await call_next(request)

        # Health endpoint remains exempt for load balancer probes
        if path == "/api/v1/health":
            return await call_next(request)

        client_ip = extract_client_ip(request)
        is_auth_route = path.startswith("/api/v1/auth/")
        bucket = "auth" if is_auth_route else "api"
        limit = (
            settings.RATE_LIMIT_AUTH_PER_MINUTE
            if is_auth_route
            else settings.RATE_LIMIT_API_PER_MINUTE
        )

        allowed, retry_after = rate_limiter.check(
            f"{bucket}:{client_ip}", limit=limit, window_seconds=60
        )
        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": "Too many requests. Please slow down and try again shortly."
                },
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
