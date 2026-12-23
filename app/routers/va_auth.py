"""Dual-Issuer VA Lighthouse OAuth 2.0 Authorization Code Grant + PKCE S256 routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.config import get_settings
from app.services.shift_profiles import (
    SESSION_COOKIE_NAME,
    new_session_id,
    resolve_session_id,
    sign_cookie_value,
)
from app.services.va_sandbox.client import AsyncRateLimiter, VASandboxClient
from app.services.va_sandbox.models import VAProvider
from app.services.va_sandbox.pkce_oauth import (
    build_authorization_url,
    compute_s256_challenge,
    exchange_authorization_code,
    generate_code_verifier,
    generate_oauth_state,
    get_provider_oauth_config,
)
from app.services.va_sandbox.token_store import VAOAuthTokenStore

router = APIRouter(prefix="/auth/va", tags=["VA Sandbox OAuth"])

_OAUTH_RATE_LIMITER = AsyncRateLimiter(max_per_minute=50)


def _is_https_request(request: Request) -> bool:
    xf_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    return xf_proto == "https" or request.url.scheme == "https"


def _get_or_create_session_id(request: Request) -> tuple[str, bool]:
    sid = resolve_session_id(request.cookies.get(SESSION_COOKIE_NAME))
    if sid == "default":
        return new_session_id(), True
    return sid, False


@router.get("/status")
def va_auth_status(request: Request) -> dict[str, Any]:
    """Return non-secret VA sandbox credential readiness, exact callback URLs, and OAuth status."""
    settings = get_settings()
    sid = resolve_session_id(request.cookies.get(SESSION_COOKIE_NAME))
    store = VAOAuthTokenStore(settings)
    base_redirect = settings.effective_oauth_redirect_base_url()
    oauth_sessions = (
        store.get_connection_status(session_id=sid)
        if sid != "default"
        else {
            "verification": {"connected": False, "expires_in_seconds": 0, "scope": ""},
            "claims": {"connected": False, "expires_in_seconds": 0, "scope": ""},
        }
    )
    return {
        "mode": settings.demo_mode,
        "sandbox_base_url": settings.va_sandbox_base_url,
        "credentials_readiness": settings.va_credentials_readiness(),
        "callbacks": {
            "verification": f"{base_redirect}/auth/va/verification/callback",
            "claims": f"{base_redirect}/auth/va/claims/callback",
        },
        "sandbox_access_forms": {
            "veteran_confirmation": "https://developer.va.gov/explore/api/veteran-confirmation/sandbox-access",
            "benefits_reference_data": "https://developer.va.gov/explore/api/benefits-reference-data/sandbox-access",
            "benefits_intake": "https://developer.va.gov/explore/api/benefits-intake/sandbox-access",
            "service_history_eligibility": "https://developer.va.gov/explore/api/veteran-service-history-and-eligibility/sandbox-access",
            "benefits_claims": "https://developer.va.gov/explore/api/benefits-claims/sandbox-access",
        },
        "oauth_sessions": oauth_sessions,
    }


@router.get("/{provider}/login")
def va_oauth_login(provider: VAProvider, request: Request) -> RedirectResponse:
    """Initiate VA Sandbox OAuth 2.0 Authorization Code Grant with PKCE S256."""
    settings = get_settings()
    if settings.demo_mode.upper() != "LIVE":
        raise HTTPException(
            status_code=503,
            detail="VA Sandbox OAuth requires DEMO_MODE=LIVE (zero-mock policy).",
        )
    cfg = get_provider_oauth_config(settings, provider)
    if not cfg.client_id or not cfg.client_secret:
        raise HTTPException(
            status_code=503,
            detail=(
                f"VA OAuth credentials for '{provider}' are not configured. "
                f"Request sandbox access at {cfg.sandbox_access_form_url} "
                f"using callback URL: {cfg.redirect_uri}"
            ),
        )

    sid, created = _get_or_create_session_id(request)
    verifier = generate_code_verifier()
    challenge = compute_s256_challenge(verifier)
    state = generate_oauth_state()

    store = VAOAuthTokenStore(settings)
    store.save_pending_state(
        state=state,
        session_id=sid,
        provider=provider,
        code_verifier=verifier,
        redirect_uri=cfg.redirect_uri,
    )

    auth_url = build_authorization_url(cfg, state=state, code_challenge=challenge)
    resp = RedirectResponse(url=auth_url, status_code=302)
    if created:
        resp.set_cookie(
            SESSION_COOKIE_NAME,
            sign_cookie_value(sid),
            httponly=True,
            secure=_is_https_request(request),
            samesite="lax",
            path="/",
        )
    return resp


@router.get("/{provider}/callback")
async def va_oauth_callback(
    provider: VAProvider,
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
) -> RedirectResponse:
    """Validate CSRF state, exchange authorization code + PKCE verifier, and store token server-side."""
    if error:
        raise HTTPException(
            status_code=400,
            detail=f"VA Sandbox OAuth returned error '{error}': {error_description or ''}".strip(),
        )
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing required OAuth 'code' or 'state' parameter.")

    settings = get_settings()
    if settings.demo_mode.upper() != "LIVE":
        raise HTTPException(
            status_code=503,
            detail="VA Sandbox OAuth callback requires DEMO_MODE=LIVE.",
        )

    sid = resolve_session_id(request.cookies.get(SESSION_COOKIE_NAME))
    if sid == "default":
        raise HTTPException(status_code=400, detail="Missing or invalid signed session cookie.")

    store = VAOAuthTokenStore(settings)
    pending = store.consume_pending_state(state=state, session_id=sid, provider=provider)
    if pending is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid, expired, or already-used OAuth state parameter.",
        )

    cfg = get_provider_oauth_config(settings, provider)
    client = VASandboxClient(settings, rate_limiter=_OAUTH_RATE_LIMITER)
    token_env = await exchange_authorization_code(
        client,
        cfg,
        code=code,
        code_verifier=str(pending["code_verifier"]),
    )
    if not token_env.ok or not isinstance(token_env.data, dict) or not token_env.data.get("access_token"):
        raise HTTPException(
            status_code=502,
            detail={
                "message": "VA Sandbox token exchange failed.",
                "upstream": token_env.model_dump(),
            },
        )

    data = token_env.data
    store.save_tokens(
        session_id=sid,
        provider=provider,
        access_token=str(data["access_token"]),
        refresh_token=str(data.get("refresh_token") or ""),
        token_type=str(data.get("token_type") or "Bearer"),
        scope=str(data.get("scope") or cfg.scopes),
        expires_in=int(data.get("expires_in") or 300),
    )
    return RedirectResponse(url=f"/?screen=intake&va_connected={provider}", status_code=302)


@router.post("/{provider}/logout")
def va_oauth_logout(provider: VAProvider, request: Request) -> JSONResponse:
    """Clear server-side VA OAuth tokens for the active browser session."""
    settings = get_settings()
    sid = resolve_session_id(request.cookies.get(SESSION_COOKIE_NAME))
    if sid != "default":
        VAOAuthTokenStore(settings).clear_tokens(session_id=sid, provider=provider)
    return JSONResponse({"ok": True, "provider": provider, "connected": False})
