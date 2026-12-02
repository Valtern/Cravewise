"""Bounded safeguards for a single-worker, single-replica beta API."""

import asyncio
import json
import logging
from collections import OrderedDict
from collections.abc import Callable
from hashlib import sha256
from ipaddress import ip_address
from math import ceil
from time import monotonic

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.settings import Settings
from app.schemas.auth import LoginRequest

logger = logging.getLogger(__name__)
RECOMMENDATION_PATHS = {"/api/v1/recommendations", "/api/v1/recommendations/incomplete-costs"}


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
        self.account_limiter = FixedWindowLimiter(settings.login_account_window_seconds)
        self.active = 0
        self.active_buckets: dict[str, int] = {}
        self.last_log: dict[tuple[str, int], float] = {}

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
                if (
                    scope["path"].startswith("/api/v1/auth/")
                    or scope["path"].rstrip("/") in RECOMMENDATION_PATHS
                ):
                    message["headers"].append((b"cache-control", b"no-store"))
            await send(message)

        method, path = scope["method"], scope["path"].rstrip("/")
        bucket = None
        if method == "POST" and path in RECOMMENDATION_PATHS:
            bucket = ("recommendations", self.settings.recommendation_rate_limit)
        elif method == "GET" and path in {"/api/v1/ingredients", "/api/v1/recipes"}:
            bucket = ("reads", self.settings.read_rate_limit)
        elif (
            method == "POST"
            and path.startswith("/api/v1/auth/")
            and path
            not in {
                "/api/v1/auth/refresh",
                "/api/v1/auth/logout",
            }
        ):
            bucket = ("auth", self.settings.auth_rate_limit)
        elif path in {
            "/api/v1/auth/refresh",
            "/api/v1/auth/logout",
            "/api/v1/auth/me",
            "/api/v1/auth/preferences",
        }:
            if method in {"GET", "POST", "PATCH", "PUT"}:
                bucket = ("auth_sessions", self.settings.auth_session_rate_limit)
        protected = path != "/health" and method != "OPTIONS"

        async def reject(status: int, detail: str, retry: int = 0) -> None:
            # Aggregate once per route class/status/minute; no PII, tokens or payloads.
            key = (bucket[0] if bucket else "other", status)
            now = monotonic()
            if now - self.last_log.get(key, -60) >= 60:
                logger.warning("api_guard_rejection bucket=%s status=%s", *key)
                self.last_log[key] = now
            await JSONResponse(
                {"detail": detail},
                status_code=status,
                headers={"Retry-After": str(retry)} if retry else None,
            )(scope, receive, send_headers)

        if (
            self.settings.minimum_android_enforced
            and self.settings.minimum_android_build > 0
            and path.startswith("/api/v1/auth/")
            and path not in {"/api/v1/auth/capabilities", "/api/v1/auth/logout"}
            and method != "OPTIONS"
        ):
            headers = {key: value for key, value in scope["headers"]}
            platform = headers.get(b"x-cravewise-platform", b"")
            raw_build = headers.get(b"x-cravewise-build", b"")
            valid_build = raw_build.isdigit() and len(raw_build) <= 10
            # Compatibility policy, not device attestation: these headers are spoofable.
            if platform not in {b"web", b"windows", b"linux", b"macos", b"ios"} and (
                not valid_build or int(raw_build) < self.settings.minimum_android_build
            ):
                await JSONResponse(
                    {
                        "detail": "Update CraveWise to continue using your account",
                        "minimum_android_build": self.settings.minimum_android_build,
                    },
                    status_code=426,
                )(scope, receive, send_headers)
                return

        if self.settings.rate_limit_enabled and bucket:
            client = client_address(scope, railway=bool(self.settings.railway_environment_id))
            try:
                address = ip_address(client)
                if address.version == 6:
                    # Privacy/rotating IPv6 interface addresses share one /64 quota.
                    client = str(int(address) >> 64) + "/64"
            except ValueError:
                pass
            retry = self.limiter.hit((client, bucket[0]), bucket[1])
            if retry:
                await reject(429, "Too many requests", retry)
                return
        # Reject exhausted clients before charging any shared admission budget.
        # These checks have no awaits between counter updates on this worker.
        if self.settings.rate_limit_enabled and protected:
            retry = self.limiter.hit(("global", "api"), self.settings.global_api_rate_limit)
            if not retry and bucket and bucket[0] in {"recommendations", "auth"}:
                ceiling = (
                    self.settings.global_recommendation_rate_limit
                    if bucket[0] == "recommendations"
                    else self.settings.global_auth_rate_limit
                )
                retry = self.limiter.hit(("global", bucket[0]), ceiling)
            if retry:
                await reject(429, "Too many requests", retry)
                return

        kind = bucket[0] if bucket else "other"
        ceiling = {
            "recommendations": self.settings.max_concurrent_recommendations,
            "auth": self.settings.max_concurrent_auth,
        }.get(kind, self.settings.max_concurrent_requests)
        if protected and (
            self.active >= self.settings.max_concurrent_requests
            or self.active_buckets.get(kind, 0) >= ceiling
        ):
            await reject(503, "API busy; retry shortly", 1)
            return
        if protected:
            self.active += 1
            self.active_buckets[kind] = self.active_buckets.get(kind, 0) + 1
        try:
            await self.dispatch(scope, receive, send_headers, reject)
        finally:
            if protected:
                self.active -= 1
                self.active_buckets[kind] -= 1

    async def dispatch(self, scope, receive, send, reject) -> None:
        if scope["method"] in {"POST", "PUT", "PATCH"}:
            # Bound actual bytes, including chunked bodies, before JSON parsing.
            buffer = bytearray()
            deadline = monotonic() + self.settings.request_body_timeout_seconds
            while True:
                try:
                    message = await asyncio.wait_for(receive(), max(0, deadline - monotonic()))
                except TimeoutError:
                    await reject(408, "Request body timed out")
                    return
                if message["type"] == "http.disconnect":
                    return
                body = message.get("body", b"")
                if len(buffer) + len(body) > self.settings.max_request_body_bytes:
                    await reject(413, "Request body too large")
                    return
                buffer.extend(body)
                if not message.get("more_body", False):
                    break

            if (
                self.settings.rate_limit_enabled
                and scope["path"].rstrip("/") == "/api/v1/auth/login"
            ):
                try:
                    # Match Request.json() decoding before using the route's
                    # validation (display names, Unicode and IDNA included).
                    email = LoginRequest.model_validate(json.loads(buffer)).email
                except RecursionError:
                    # The route uses the same JSON decoder and would fail again.
                    await reject(422, "Invalid login request")
                    return
                except ValueError:
                    # Invalid credentials cannot reach password verification.
                    email = None
                if email is not None:
                    key = sha256(str(email).encode()).hexdigest()
                    retry = self.account_limiter.hit(
                        (key, "login"), self.settings.login_account_rate_limit
                    )
                    if retry:
                        await reject(429, "Too many requests", retry)
                        return

            async def buffered_receive() -> Message:
                nonlocal buffer
                if buffer is not None:
                    body = bytes(buffer)
                    buffer = None
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            await self.app(scope, buffered_receive, send)
        else:
            await self.app(scope, receive, send)
