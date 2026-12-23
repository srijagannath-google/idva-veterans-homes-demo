"""Server-to-Server VA Lighthouse OAuth 2.0 Client Credentials Grant (CCG) via RS256 JWT."""

from __future__ import annotations

import asyncio
import base64
import json
import time
import uuid
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from app.config import Settings
from app.services.va_sandbox.client import VASandboxClient

CCG_ASSERTION_TYPE = "urn:ietf:params:oauth:client-assertion-type:jwt-bearer"
SANDBOX_CCG_FORM_URL = (
    "https://developer.va.gov/explore/api/veteran-service-history-and-eligibility/sandbox-access"
)

# In-memory short-lived CCG token cache keyed by (client_id, token_url, scope)
_CCG_TOKEN_CACHE: dict[tuple[str, str, str], tuple[float, str]] = {}
_CCG_LOCK = asyncio.Lock()


def clear_ccg_token_cache() -> None:
    """Clear cached CCG bearer tokens (used in tests and explicit reset)."""
    _CCG_TOKEN_CACHE.clear()


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def load_ccg_private_key(settings: Settings) -> rsa.RSAPrivateKey:
    """Load RSA private key from VA_CCG_PRIVATE_KEY_PEM (Secret Manager) or VA_CCG_PRIVATE_KEY_PATH."""
    pem_text = settings.va_ccg_private_key_pem.strip()
    if not pem_text and settings.va_ccg_private_key_path.strip():
        key_path = Path(settings.va_ccg_private_key_path.strip()).expanduser()
        if not key_path.is_file():
            raise ValueError(f"VA_CCG_PRIVATE_KEY_PATH does not exist: {key_path}")
        pem_text = key_path.read_text(encoding="utf-8")

    if not pem_text:
        raise ValueError(
            "VA CCG private key is not configured (set VA_CCG_PRIVATE_KEY_PEM or VA_CCG_PRIVATE_KEY_PATH). "
            "Run `.venv/bin/python scripts/generate_va_ccg_jwk.py` to generate a keypair."
        )

    # Support escaped newlines when injected via single-line env vars
    if "\\n" in pem_text and "-----BEGIN" in pem_text:
        pem_text = pem_text.replace("\\n", "\n")

    key = serialization.load_pem_private_key(pem_text.encode("utf-8"), password=None)
    if not isinstance(key, rsa.RSAPrivateKey):
        raise ValueError("VA CCG private key must be an RSA private key (RS256).")
    return key


def build_ccg_client_assertion(
    *,
    client_id: str,
    audience: str,
    private_key: rsa.RSAPrivateKey,
    key_id: str = "",
    ttl_seconds: int = 240,
) -> str:
    """Sign an RFC 7519 RS256 client_assertion JWT valid for <= 300s per VA Lighthouse CCG spec."""
    now = int(time.time())
    bounded_ttl = max(30, min(int(ttl_seconds), 300))

    header: dict[str, Any] = {"alg": "RS256", "typ": "JWT"}
    if key_id.strip():
        header["kid"] = key_id.strip()

    payload = {
        "iss": client_id,
        "sub": client_id,
        "aud": audience,
        "iat": now,
        "exp": now + bounded_ttl,
        "jti": str(uuid.uuid4()),
    }

    header_b64 = _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")

    signature = private_key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    return f"{header_b64}.{payload_b64}.{_b64url(signature)}"


async def fetch_ccg_access_token(
    settings: Settings,
    client: VASandboxClient,
    *,
    scopes: str | None = None,
    force_refresh: bool = False,
) -> tuple[str, dict[str, Any] | None]:
    """Obtain (and cache) a live server-to-server VA CCG Bearer token with zero human login."""
    client.assert_live_mode()
    client_id = settings.va_ccg_client_id.strip()
    if not client_id:
        raise ValueError(
            "VA_CCG_CLIENT_ID is not configured. "
            f"Submit the CCG sandbox form at {SANDBOX_CCG_FORM_URL} with your public JWK."
        )

    token_url = settings.va_ccg_token_url.strip()
    audience = (settings.va_ccg_audience or token_url).strip()
    eff_scopes = (scopes or settings.va_ccg_scopes).strip()
    cache_key = (client_id, token_url, eff_scopes)

    async with _CCG_LOCK:
        now = time.monotonic()
        if not force_refresh and cache_key in _CCG_TOKEN_CACHE:
            expires_at, cached_token = _CCG_TOKEN_CACHE[cache_key]
            if expires_at > now + 30.0:
                return cached_token, None

        private_key = load_ccg_private_key(settings)
        assertion = build_ccg_client_assertion(
            client_id=client_id,
            audience=audience,
            private_key=private_key,
            key_id=settings.va_ccg_key_id,
        )

        env = await client.request_json(
            "POST",
            token_url,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "client_credentials",
                "client_assertion_type": CCG_ASSERTION_TYPE,
                "client_assertion": assertion,
                "scope": eff_scopes,
            },
            max_retries=1,
        )
        if not env.ok or not isinstance(env.data, dict) or not env.data.get("access_token"):
            raise RuntimeError(
                f"VA CCG token exchange failed (HTTP {env.telemetry.http_status}): {env.error or env.data}"
            )

        access_token = str(env.data["access_token"])
        expires_in = int(env.data.get("expires_in") or 300)
        _CCG_TOKEN_CACHE[cache_key] = (now + max(expires_in, 60), access_token)
        return access_token, env.telemetry.model_dump()
