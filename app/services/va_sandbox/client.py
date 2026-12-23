"""Shared async httpx client for Federal VA Lighthouse Sandbox with <=50 req/min rate limiting."""

from __future__ import annotations

import asyncio
import time
from collections import deque
from collections.abc import Callable
from typing import Any

import httpx

from app.config import Settings
from app.services.va_sandbox.models import LiveApiEnvelope, TelemetryMetadata

MAX_ALLOWED_VA_RPM = 50


class AsyncRateLimiter:
    """Monotonic sliding-window async rate limiter capped at <= 50 req/min (VA limit is 60/min)."""

    def __init__(self, max_per_minute: int = 50, window_seconds: float = 60.0) -> None:
        if max_per_minute < 1:
            raise ValueError("max_per_minute must be >= 1")
        self.max_per_minute = min(max_per_minute, MAX_ALLOWED_VA_RPM)
        self.window_seconds = window_seconds
        self._timestamps: deque[float] = deque()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        while True:
            async with self._lock:
                now = time.monotonic()
                cutoff = now - self.window_seconds
                while self._timestamps and self._timestamps[0] <= cutoff:
                    self._timestamps.popleft()
                if len(self._timestamps) < self.max_per_minute:
                    self._timestamps.append(now)
                    return
                sleep_for = max(0.01, (self._timestamps[0] + self.window_seconds) - now)
            await asyncio.sleep(sleep_for)


class VASandboxClient:
    """Empirical async HTTP client for https://sandbox-api.va.gov (zero mocking)."""

    def __init__(
        self,
        settings: Settings,
        rate_limiter: AsyncRateLimiter | None = None,
        on_telemetry: Callable[[TelemetryMetadata], None] | None = None,
    ) -> None:
        self.settings = settings
        self.base_url = settings.va_sandbox_base_url.rstrip("/")
        self.rate_limiter = rate_limiter or AsyncRateLimiter(
            max_per_minute=min(settings.va_max_requests_per_minute, MAX_ALLOWED_VA_RPM)
        )
        self.on_telemetry = on_telemetry

    def assert_live_mode(self) -> None:
        """Fail fast when DEMO_MODE != LIVE (enforced by test_no_mock_policy.py)."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError(
                "VA Lighthouse Sandbox calls require DEMO_MODE=LIVE (zero-mock policy). "
                "Switch DEMO_MODE=LIVE to execute real calls against sandbox-api.va.gov."
            )

    def _emit_telemetry(self, meta: TelemetryMetadata) -> None:
        if self.on_telemetry is not None:
            try:
                self.on_telemetry(meta)
            except Exception:
                pass

    async def request_json(
        self,
        method: str,
        url_or_path: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: Any | None = None,
        max_retries: int = 2,
    ) -> LiveApiEnvelope:
        """Execute a live HTTP call against VA Sandbox and return exact empirical telemetry."""
        self.assert_live_mode()

        url = (
            url_or_path
            if url_or_path.startswith(("http://", "https://"))
            else f"{self.base_url}/{url_or_path.lstrip('/')}"
        )
        req_headers = {"Accept": "application/json", **(headers or {})}

        attempt = 0
        last_exc: Exception | None = None

        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=5.0)) as client:
            while attempt <= max_retries:
                await self.rate_limiter.acquire()
                t0 = time.perf_counter()
                try:
                    resp = await client.request(
                        method=method.upper(),
                        url=url,
                        headers=req_headers,
                        params=params,
                        json=json_body,
                        data=data,
                        files=files,
                    )
                except httpx.HTTPError as exc:
                    last_exc = exc
                    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                    if attempt < max_retries:
                        attempt += 1
                        await asyncio.sleep(min(0.5 * (2**attempt), 3.0))
                        continue
                    meta = TelemetryMetadata(
                        target_url=url,
                        method=method.upper(),
                        http_status=502,
                        latency_ms=latency_ms,
                    )
                    self._emit_telemetry(meta)
                    return LiveApiEnvelope(
                        ok=False,
                        telemetry=meta,
                        data=None,
                        error={
                            "code": "UPSTREAM_NETWORK_ERROR",
                            "message": f"Network error calling VA Sandbox: {exc}",
                        },
                    )

                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                retry_after_raw = resp.headers.get("retry-after")

                if resp.status_code in (429, 503) and attempt < max_retries:
                    attempt += 1
                    wait_s = 1.0
                    if retry_after_raw:
                        try:
                            wait_s = min(float(retry_after_raw), 5.0)
                        except ValueError:
                            wait_s = min(0.5 * (2**attempt), 3.0)
                    else:
                        wait_s = min(0.5 * (2**attempt), 3.0)
                    await asyncio.sleep(wait_s)
                    continue

                meta = TelemetryMetadata(
                    target_url=str(resp.url),
                    method=method.upper(),
                    http_status=resp.status_code,
                    latency_ms=latency_ms,
                    rate_limit_limit=resp.headers.get("ratelimit-limit")
                    or resp.headers.get("x-ratelimit-limit"),
                    rate_limit_remaining=resp.headers.get("ratelimit-remaining")
                    or resp.headers.get("x-ratelimit-remaining"),
                    retry_after=retry_after_raw,
                    cache_hit=False,
                )
                self._emit_telemetry(meta)

                parsed_body: Any
                try:
                    parsed_body = resp.json() if resp.content else {}
                except ValueError:
                    parsed_body = {"raw_text": resp.text[:2000]}

                if 200 <= resp.status_code < 300:
                    return LiveApiEnvelope(ok=True, telemetry=meta, data=parsed_body, error=None)

                return LiveApiEnvelope(
                    ok=False,
                    telemetry=meta,
                    data=None,
                    error={
                        "http_status": resp.status_code,
                        "upstream_body": parsed_body,
                    },
                )

        # Defensive fallback (loop always returns above)
        meta = TelemetryMetadata(
            target_url=url,
            method=method.upper(),
            http_status=502,
            latency_ms=0.0,
        )
        return LiveApiEnvelope(
            ok=False,
            telemetry=meta,
            error={"code": "UPSTREAM_ERROR", "message": str(last_exc or "Unknown upstream error")},
        )
