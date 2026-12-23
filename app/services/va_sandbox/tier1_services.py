"""Tier 1 Federal VA Lighthouse Sandbox services (API Key — Zero OAuth)."""

from __future__ import annotations

import io
import json
import time
from typing import Any

from app.config import Settings
from app.services.va_sandbox.client import VASandboxClient
from app.services.va_sandbox.models import (
    BENEFITS_REFERENCE_DATASETS,
    DocumentUploadMetadata,
    LiveApiEnvelope,
    TelemetryMetadata,
    VeteranConfirmationRequest,
)

# Module-level TTL cache for static Benefits Reference Data v1 datasets
_REFERENCE_CACHE: dict[tuple[str, int, int], tuple[float, LiveApiEnvelope]] = {}


def clear_reference_cache() -> None:
    """Clear in-memory Benefits Reference Data TTL cache (used in tests and reset)."""
    _REFERENCE_CACHE.clear()


def _build_synthetic_demo_pdf(metadata: DocumentUploadMetadata) -> bytes:
    """Generate a minimal valid 1-page synthetic PDF in memory for one-click VA Intake sandbox proof."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(72, 720, "FEDERAL VA LIGHTHOUSE SANDBOX — SYNTHETIC TEST DOCUMENT")
    c.setFont("Helvetica", 11)
    c.drawString(72, 692, f"Synthetic Veteran: {metadata.veteranFirstName} {metadata.veteranLastName}")
    c.drawString(72, 674, f"Synthetic File Number: {metadata.fileNumber} | ZIP: {metadata.zipCode}")
    c.drawString(72, 656, f"Doc Type: {metadata.docType} | Business Line: {metadata.businessLine}")
    c.drawString(72, 630, "NOTICE: 100% synthetic test payload for sandbox-api.va.gov connectivity verification.")
    c.showPage()
    c.save()
    return buf.getvalue()


class VeteranConfirmationService:
    """Tier 1: POST /services/veteran-confirmation/v1/status (exact camelCase payload)."""

    SANDBOX_ACCESS_FORM_URL = (
        "https://developer.va.gov/explore/api/veteran-confirmation/sandbox-access"
    )

    def __init__(self, settings: Settings, client: VASandboxClient) -> None:
        self.settings = settings
        self.client = client

    async def confirm_status(self, req: VeteranConfirmationRequest) -> LiveApiEnvelope:
        self.client.assert_live_mode()
        api_key = self.settings.va_confirmation_api_key.strip()
        if not api_key:
            raise ValueError(
                "VA_CONFIRMATION_API_KEY is not configured. "
                f"Request a sandbox API key at {self.SANDBOX_ACCESS_FORM_URL}."
            )
        payload = req.model_dump(exclude_none=True)
        return await self.client.request_json(
            "POST",
            "/services/veteran-confirmation/v1/status",
            headers={"apiKey": api_key, "Content-Type": "application/json"},
            json_body=payload,
        )


class BenefitsReferenceDataService:
    """Tier 1: GET /services/benefits-reference-data/v1/{dataset} with 15-min TTL cache."""

    SANDBOX_ACCESS_FORM_URL = (
        "https://developer.va.gov/explore/api/benefits-reference-data/sandbox-access"
    )

    def __init__(self, settings: Settings, client: VASandboxClient) -> None:
        self.settings = settings
        self.client = client

    async def get_dataset(
        self,
        dataset: str,
        *,
        page: int = 1,
        page_size: int = 20,
        bypass_cache: bool = False,
    ) -> LiveApiEnvelope:
        self.client.assert_live_mode()
        if dataset not in BENEFITS_REFERENCE_DATASETS:
            raise ValueError(
                f"Unsupported Benefits Reference dataset '{dataset}'. "
                f"Allowed datasets: {', '.join(BENEFITS_REFERENCE_DATASETS)}."
            )
        api_key = self.settings.va_reference_data_api_key.strip()
        if not api_key:
            raise ValueError(
                "VA_REFERENCE_DATA_API_KEY is not configured. "
                f"Request a sandbox API key at {self.SANDBOX_ACCESS_FORM_URL}."
            )

        cache_key = (dataset, page, page_size)
        now = time.monotonic()
        if not bypass_cache and cache_key in _REFERENCE_CACHE:
            expires_at, cached_env = _REFERENCE_CACHE[cache_key]
            if expires_at > now:
                cached_meta = TelemetryMetadata(
                    **{
                        **cached_env.telemetry.model_dump(),
                        "cache_hit": True,
                        "latency_ms": 0.0,
                    }
                )
                return LiveApiEnvelope(
                    ok=cached_env.ok,
                    telemetry=cached_meta,
                    data=cached_env.data,
                    error=cached_env.error,
                )

        env = await self.client.request_json(
            "GET",
            f"/services/benefits-reference-data/v1/{dataset}",
            headers={"apikey": api_key},
            params={"page": page, "pageSize": page_size},
        )
        if env.ok:
            ttl = max(int(self.settings.va_reference_cache_ttl_seconds), 30)
            _REFERENCE_CACHE[cache_key] = (now + ttl, env)
        return env


class BenefitsIntakeService:
    """Tier 1: 3-step live upload & status polling on /services/vba_documents/v1."""

    SANDBOX_ACCESS_FORM_URL = (
        "https://developer.va.gov/explore/api/benefits-intake/sandbox-access"
    )

    def __init__(self, settings: Settings, client: VASandboxClient) -> None:
        self.settings = settings
        self.client = client

    def _require_key(self) -> str:
        api_key = self.settings.va_benefits_intake_api_key.strip()
        if not api_key:
            raise ValueError(
                "VA_BENEFITS_INTAKE_API_KEY is not configured. "
                f"Request a sandbox API key at {self.SANDBOX_ACCESS_FORM_URL}."
            )
        return api_key

    async def upload_document(
        self,
        metadata: DocumentUploadMetadata,
        *,
        pdf_bytes: bytes | None = None,
        filename: str = "synthetic_claim_packet.pdf",
    ) -> dict[str, Any]:
        """Execute VA Benefits Intake Steps 1 & 2 (POST /uploads → PUT presigned location)."""
        self.client.assert_live_mode()
        api_key = self._require_key()

        step1 = await self.client.request_json(
            "POST",
            "/services/vba_documents/v1/uploads",
            headers={"apikey": api_key},
        )
        if not step1.ok or not isinstance(step1.data, dict):
            return {
                "ok": False,
                "guid": None,
                "step1_create_upload": step1.model_dump(),
                "step2_put_document": None,
            }

        data_node = step1.data.get("data") or {}
        guid = data_node.get("id")
        location = (data_node.get("attributes") or {}).get("location")
        if not guid or not location:
            return {
                "ok": False,
                "guid": guid,
                "step1_create_upload": step1.model_dump(),
                "step2_put_document": None,
                "error": "VA /uploads response did not include data.id and data.attributes.location.",
            }

        raw_pdf = pdf_bytes if pdf_bytes else _build_synthetic_demo_pdf(metadata)
        meta_json = json.dumps(metadata.model_dump(exclude_none=True))

        step2 = await self.client.request_json(
            "PUT",
            str(location),
            files={
                "metadata": ("metadata.json", meta_json.encode("utf-8"), "application/json"),
                "content": (filename, raw_pdf, "application/pdf"),
            },
            max_retries=1,
        )
        return {
            "ok": step2.ok,
            "guid": guid,
            "step1_create_upload": step1.model_dump(),
            "step2_put_document": step2.model_dump(),
        }

    async def get_upload_status(self, guid: str) -> LiveApiEnvelope:
        """Step 3: Poll live VA Benefits Intake status for a submission GUID."""
        self.client.assert_live_mode()
        api_key = self._require_key()
        return await self.client.request_json(
            "GET",
            f"/services/vba_documents/v1/uploads/{guid}",
            headers={"apikey": api_key},
        )

    async def validate_document(self, pdf_bytes: bytes) -> LiveApiEnvelope:
        """Pre-flight PDF validation via /services/vba_documents/v1/uploads/validate_document."""
        self.client.assert_live_mode()
        api_key = self._require_key()
        return await self.client.request_json(
            "POST",
            "/services/vba_documents/v1/uploads/validate_document",
            headers={"apikey": api_key, "Content-Type": "application/pdf"},
            data=None,
            files={"document": ("document.pdf", pdf_bytes, "application/pdf")},
        )
