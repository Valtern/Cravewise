"""Small, per-process safeguards for the development API."""

from collections import OrderedDict
from collections.abc import Callable
from ipaddress import ip_address
from math import ceil
from time import monotonic

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings


class FixedWindowLimiter:
    """Called synchronously on the worker event loop; no awaits between read and write."""

    def __init__(
        self, window_seconds: int, *, clock: Callable[[], float] = monotonic, capacity: int = 10000
    ) -> None:
        self.window_seconds = window_seconds
        self.clock = clock
        self.capacity = capacity
        self.buckets: OrderedDict[tuple[str, str], tuple[float, int]] = OrderedDict()

    def hit(self, key: tuple[str, str], limit: int) -> int:
        """Return zero when allowed, otherwise integer seconds until retry."""
        now = self.clock()
        while self.buckets and next(iter(self.buckets.values()))[0] <= now:
            self.buckets.popitem(last=False)
        if key in self.buckets:
            expires, count = self.buckets[key]
            if count >= limit:
                return max(1, ceil(expires - now))
            self.buckets[key] = (expires, count + 1)
        else:
            if len(self.buckets) >= self.capacity:
                # Keep active counters intact under rotating-address abuse.
                return max(1, ceil(next(iter(self.buckets.values()))[0] - now))
            self.buckets[key] = (now + self.window_seconds, 1)
        return 0


def client_address(scope: Scope, *, railway: bool) -> str:
    """Railway ingress supplies X-Real-IP. Local callers use the socket peer."""
    if railway:
        values = [value for name, value in scope["headers"] if name == b"x-real-ip"]
        if len(values) == 1:
            try:
                return str(ip_address(values[0].decode("ascii")))
            except (ValueError, UnicodeDecodeError):
                pass
    client = scope.get("client")
    return client[0] if client else "unknown"


class APISafeguards:
    def __init__(self, app: ASGIApp, *, settings: Settings, limiter: FixedWindowLimiter) -> None:
        self.app = app
        self.settings = settings
        self.limiter = limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [
                    *message["headers"],
                    (b"x-content-type-options", b"nosniff"),
                ]
                if scope["path"].startswith("/api/v1/auth/"):
                    message["headers"].append((b"cache-control", b"no-store"))
            await send(message)

        method, path = scope["method"], scope["path"].rstrip("/")
        bucket = None
        if method == "POST" and path == "/api/v1/recommendations":
            bucket = ("recommendations", self.settings.recommendation_rate_limit)
        elif method == "GET" and path in {"/api/v1/ingredients", "/api/v1/recipes"}:
            bucket = ("reads", self.settings.read_rate_limit)
        elif method == "POST" and path in {"/api/v1/auth/login", "/api/v1/auth/register"}:
            bucket = ("auth", self.settings.auth_rate_limit)
        elif path in {
            "/api/v1/auth/refresh",
            "/api/v1/auth/logout",
            "/api/v1/auth/me",
            "/api/v1/auth/preferences",
        }:
            if method in {"GET", "POST", "PATCH", "PUT"}:
                bucket = ("auth_sessions", self.settings.auth_session_rate_limit)
        if self.settings.rate_limit_enabled and bucket:
            client = client_address(scope, railway=bool(self.settings.railway_environment_id))
            retry = self.limiter.hit((client, bucket[0]), bucket[1])
            if retry:
                await JSONResponse(
                    {"detail": "Too many requests"},
                    status_code=429,
                    headers={"Retry-After": str(retry)},
                )(scope, receive, send_headers)
                return

        if method in {"POST", "PUT", "PATCH"}:
            # Bound actual bytes, including chunked bodies, before JSON parsing.
            buffer = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                body = message.get("body", b"")
                if len(buffer) + len(body) > self.settings.max_request_body_bytes:
                    await JSONResponse({"detail": "Request body too large"}, status_code=413)(
                        scope, receive, send_headers
                    )
                    return
                buffer.extend(body)
                if not message.get("more_body", False):
                    break

            async def buffered_receive() -> Message:
                nonlocal buffer
                if buffer is not None:
                    body = bytes(buffer)
                    buffer = None
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            await self.app(scope, buffered_receive, send_headers)
        else:
            await self.app(scope, receive, send_headers)
