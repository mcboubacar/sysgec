import time
import uuid

from fastapi import Request
from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import Settings
from app.observability import HTTP_LATENCY, HTTP_REQUESTS


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        response.headers.setdefault("X-Request-ID", str(uuid.uuid4()))
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, settings: Settings):
        super().__init__(app)
        self.settings = settings

    async def dispatch(self, request: Request, call_next):
        if not self.settings.rate_limit_enabled or request.url.path in {"/health", "/ready"}:
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        bucket = int(time.time() // 60)
        key = f"sysgec:rate-limit:{client_ip}:{bucket}"
        redis = Redis.from_url(self.settings.redis_url, decode_responses=True)
        try:
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, 60)
        except Exception:
            return JSONResponse(
                status_code=503,
                content={"detail": "Service de limitation de débit indisponible"},
            )
        finally:
            await redis.aclose()
        if count > self.settings.rate_limit_per_minute:
            return JSONResponse(
                status_code=429,
                content={"detail": "Trop de requêtes"},
                headers={"Retry-After": "60"},
            )
        return await call_next(request)


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        # Keep one series per route, including when a request carries an object UUID.
        path = getattr(request.scope.get("route"), "path", "unmatched")
        HTTP_REQUESTS.labels(request.method, path, str(response.status_code)).inc()
        HTTP_LATENCY.labels(request.method, path).observe(time.perf_counter() - started)
        return response
