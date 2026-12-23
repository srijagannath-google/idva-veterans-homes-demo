"""RFC 7636 PKCE (S256) and Dual-Issuer VA Lighthouse OAuth 2.0 Authorization Code Grant helpers."""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode

from app.config import Settings
from app.services.va_sandbox.client import VASandboxClient
from app.services.va_sandbox.models import LiveApiEnvelope, VAProvider

VERIFICATION_SCOPES = (
    "openid profile offline_access "
    "veteran_status.read service_history.read disability_rating.read "
    "disability_rating_summary.read enrolled_benefits.read flashes.read "
    "permanent_and_total_disability.read"
)

CLAIMS_SCOPES = "openid profile offline_access claim.read"


@dataclass(frozen=True)
class ProviderOAuthConfig:
    provider: VAProvider
    client_id: str
    client_secret: str
    auth_url: str
    token_url: str
    redirect_uri: str
    scopes: str
    sandbox_access_form_url: str


def generate_code_verifier() -> str:
    """Return a cryptographically random RFC 7636 code_verifier (86 URL-safe chars)."""
    return secrets.token_urlsafe(64)


def compute_s256_challenge(code_verifier: str) -> str:
    """Compute unpadded base64url(SHA-256(code_verifier)) per RFC 7636 S256."""
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def generate_oauth_state() -> str:
    """Return a high-entropy CSRF state token."""
    return secrets.token_urlsafe(32)


def get_provider_oauth_config(settings: Settings, provider: VAProvider) -> ProviderOAuthConfig:
    """Resolve dual-issuer OAuth configuration for `verification` or `claims`."""
    base_redirect = settings.effective_oauth_redirect_base_url()
    if provider == "verification":
        return ProviderOAuthConfig(
            provider="verification",
            client_id=settings.va_verification_client_id.strip(),
            client_secret=settings.va_verification_client_secret.strip(),
            auth_url=settings.va_verification_auth_url.strip(),
            token_url=settings.va_verification_token_url.strip(),
            redirect_uri=f"{base_redirect}/auth/va/verification/callback",
            scopes=VERIFICATION_SCOPES,
            sandbox_access_form_url="https://developer.va.gov/explore/api/veteran-service-history-and-eligibility/sandbox-access",
        )
    if provider == "claims":
        return ProviderOAuthConfig(
            provider="claims",
            client_id=settings.va_claims_client_id.strip(),
            client_secret=settings.va_claims_client_secret.strip(),
            auth_url=settings.va_claims_auth_url.strip(),
            token_url=settings.va_claims_token_url.strip(),
            redirect_uri=f"{base_redirect}/auth/va/claims/callback",
            scopes=CLAIMS_SCOPES,
            sandbox_access_form_url="https://developer.va.gov/explore/api/benefits-claims/sandbox-access",
        )
    raise ValueError(f"Unsupported VA OAuth provider '{provider}'. Expected 'verification' or 'claims'.")


def build_authorization_url(
    cfg: ProviderOAuthConfig,
    *,
    state: str,
    code_challenge: str,
) -> str:
    """Construct the VA Lighthouse OAuth 2.0 Authorization Code Grant URL with PKCE S256."""
    if not cfg.client_id:
        raise ValueError(
            f"VA OAuth client_id is not configured for provider '{cfg.provider}'. "
            f"Request sandbox access at {cfg.sandbox_access_form_url} with callback {cfg.redirect_uri}."
        )
    params = {
        "client_id": cfg.client_id,
        "redirect_uri": cfg.redirect_uri,
        "response_type": "code",
        "scope": cfg.scopes,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{cfg.auth_url}?{urlencode(params)}"


async def exchange_authorization_code(
    client: VASandboxClient,
    cfg: ProviderOAuthConfig,
    *,
    code: str,
    code_verifier: str,
) -> LiveApiEnvelope:
    """Exchange OAuth authorization code + PKCE verifier at VA's provider token endpoint."""
    if not cfg.client_id or not cfg.client_secret:
        raise ValueError(
            f"VA OAuth client_id/client_secret missing for provider '{cfg.provider}'."
        )
    form_data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": cfg.redirect_uri,
        "client_id": cfg.client_id,
        "client_secret": cfg.client_secret,
        "code_verifier": code_verifier,
    }
    return await client.request_json(
        "POST",
        cfg.token_url,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data=form_data,
        max_retries=1,
    )
