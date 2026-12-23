"""Tier 2 Federal VA Lighthouse Sandbox services (OAuth 2.0 Authorization Code Grant + PKCE S256)."""

from __future__ import annotations

import asyncio
from typing import Any

from app.config import Settings
from app.services.va_sandbox.client import VASandboxClient
from app.services.va_sandbox.models import DemographicMatchV2Request, LiveApiEnvelope


def evaluate_idva_fee_exemption_from_va_rating(
    disability_rating_envelope: LiveApiEnvelope,
) -> dict[str, Any]:
    """Deterministically map live VA combined_disability_rating to 38 CFR § 51.41 ($0 IDVA fee)."""
    if not disability_rating_envelope.ok or not isinstance(disability_rating_envelope.data, dict):
        return {
            "evaluated": False,
            "combined_disability_rating": None,
            "exempt_from_monthly_maintenance_fee": False,
            "statute": "38 CFR § 51.41",
            "summary": "Live VA disability rating unavailable — verify via VA Sandbox OAuth.",
        }

    attrs = (disability_rating_envelope.data.get("data") or {}).get("attributes") or {}
    raw_rating = attrs.get("combined_disability_rating")
    try:
        rating_pct = int(raw_rating) if raw_rating is not None else None
    except (TypeError, ValueError):
        rating_pct = None

    exempt = rating_pct is not None and rating_pct >= 70
    return {
        "evaluated": rating_pct is not None,
        "combined_disability_rating": rating_pct,
        "combined_effective_date": attrs.get("combined_effective_date"),
        "exempt_from_monthly_maintenance_fee": exempt,
        "statute": "38 CFR § 51.41",
        "summary": (
            f"VA Combined Disability Rating {rating_pct}% (≥70%) — Exempt from monthly IDVA maintenance charge ($0/month)."
            if exempt
            else (
                f"VA Combined Disability Rating {rating_pct}% (<70%) — Standard income-based IDVA maintenance fee applies (assets excluded)."
                if rating_pct is not None
                else "Combined disability rating field not present in VA response."
            )
        ),
    }


class ServiceHistoryEligibilityService:
    """Tier 2: /services/veteran_verification/v2/* (underscore in path; snake_case POST body)."""

    BASE_PATH = "/services/veteran_verification/v2"

    def __init__(self, settings: Settings, client: VASandboxClient) -> None:
        self.settings = settings
        self.client = client

    def _auth_headers(self, access_token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {access_token}"}

    async def get_status(self, access_token: str) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET", f"{self.BASE_PATH}/status", headers=self._auth_headers(access_token)
        )

    async def get_service_history(self, access_token: str) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET", f"{self.BASE_PATH}/service_history", headers=self._auth_headers(access_token)
        )

    async def get_disability_rating(self, access_token: str) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET", f"{self.BASE_PATH}/disability_rating", headers=self._auth_headers(access_token)
        )

    async def get_disability_rating_summary(self, access_token: str) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET",
            f"{self.BASE_PATH}/summary/disability_rating",
            headers=self._auth_headers(access_token),
        )

    async def get_enrolled_benefits(self, access_token: str) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET", f"{self.BASE_PATH}/enrolled_benefits", headers=self._auth_headers(access_token)
        )

    async def get_flashes(self, access_token: str) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET", f"{self.BASE_PATH}/flashes", headers=self._auth_headers(access_token)
        )

    async def get_permanent_and_total_disability(self, access_token: str) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET",
            f"{self.BASE_PATH}/permanent_and_total_disability",
            headers=self._auth_headers(access_token),
        )

    async def post_demographic_status(
        self, req: DemographicMatchV2Request, access_token: str
    ) -> LiveApiEnvelope:
        """POST /services/veteran_verification/v2/status with exact snake_case + `zipcode`."""
        return await self.client.request_json(
            "POST",
            f"{self.BASE_PATH}/status",
            headers={**self._auth_headers(access_token), "Content-Type": "application/json"},
            json_body=req.model_dump(exclude_none=True),
        )

    async def post_demographic_service_history(
        self, req: DemographicMatchV2Request, access_token: str
    ) -> LiveApiEnvelope:
        """Server-to-server CCG POST /services/veteran_verification/v2/service_history."""
        return await self.client.request_json(
            "POST",
            f"{self.BASE_PATH}/service_history",
            headers={**self._auth_headers(access_token), "Content-Type": "application/json"},
            json_body=req.model_dump(exclude_none=True),
        )

    async def post_demographic_disability_rating(
        self, req: DemographicMatchV2Request, access_token: str
    ) -> LiveApiEnvelope:
        """Server-to-server CCG POST /services/veteran_verification/v2/disability_rating."""
        return await self.client.request_json(
            "POST",
            f"{self.BASE_PATH}/disability_rating",
            headers={**self._auth_headers(access_token), "Content-Type": "application/json"},
            json_body=req.model_dump(exclude_none=True),
        )

    async def post_demographic_enrolled_benefits(
        self, req: DemographicMatchV2Request, access_token: str
    ) -> LiveApiEnvelope:
        """Server-to-server CCG POST /services/veteran_verification/v2/enrolled_benefits."""
        return await self.client.request_json(
            "POST",
            f"{self.BASE_PATH}/enrolled_benefits",
            headers={**self._auth_headers(access_token), "Content-Type": "application/json"},
            json_body=req.model_dump(exclude_none=True),
        )

    async def get_ccg_veteran_profile(
        self, req: DemographicMatchV2Request, access_token: str
    ) -> dict[str, Any]:
        """Server-to-server CCG profile lookup (zero ID.me login, zero callback URL)."""
        status_env, history_env, rating_env, benefits_env = await asyncio.gather(
            self.post_demographic_status(req, access_token),
            self.post_demographic_service_history(req, access_token),
            self.post_demographic_disability_rating(req, access_token),
            self.post_demographic_enrolled_benefits(req, access_token),
        )
        fee_exemption = evaluate_idva_fee_exemption_from_va_rating(rating_env)
        return {
            "ok": any(e.ok for e in (status_env, history_env, rating_env, benefits_env)),
            "auth_mode": "server_to_server_ccg",
            "idva_fee_exemption": fee_exemption,
            "status": status_env.model_dump(),
            "service_history": history_env.model_dump(),
            "disability_rating": rating_env.model_dump(),
            "enrolled_benefits": benefits_env.model_dump(),
        }

    async def get_veteran_profile(self, access_token: str) -> dict[str, Any]:
        """Fetch status, service_history, disability_rating, and enrolled_benefits concurrently."""
        status_env, history_env, rating_env, benefits_env = await asyncio.gather(
            self.get_status(access_token),
            self.get_service_history(access_token),
            self.get_disability_rating(access_token),
            self.get_enrolled_benefits(access_token),
        )
        fee_exemption = evaluate_idva_fee_exemption_from_va_rating(rating_env)
        return {
            "ok": any(e.ok for e in (status_env, history_env, rating_env, benefits_env)),
            "idva_fee_exemption": fee_exemption,
            "status": status_env.model_dump(),
            "service_history": history_env.model_dump(),
            "disability_rating": rating_env.model_dump(),
            "enrolled_benefits": benefits_env.model_dump(),
        }


class BenefitsClaimsService:
    """Tier 2: /services/claims/v1/claims and /claims/{claim_id}."""

    BASE_PATH = "/services/claims/v1"

    def __init__(self, settings: Settings, client: VASandboxClient) -> None:
        self.settings = settings
        self.client = client

    def _headers(
        self, access_token: str, rep_headers: dict[str, str] | None = None
    ) -> dict[str, str]:
        hdrs = {"Authorization": f"Bearer {access_token}"}
        if rep_headers:
            for key in ("X-VA-SSN", "X-VA-First-Name", "X-VA-Last-Name", "X-VA-Birth-Date"):
                val = (rep_headers.get(key) or "").strip()
                if val:
                    hdrs[key] = val
        return hdrs

    async def list_claims(
        self, access_token: str, rep_headers: dict[str, str] | None = None
    ) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET",
            f"{self.BASE_PATH}/claims",
            headers=self._headers(access_token, rep_headers),
        )

    async def get_claim(
        self,
        claim_id: str,
        access_token: str,
        rep_headers: dict[str, str] | None = None,
    ) -> LiveApiEnvelope:
        return await self.client.request_json(
            "GET",
            f"{self.BASE_PATH}/claims/{claim_id}",
            headers=self._headers(access_token, rep_headers),
        )
