"""Typed Pydantic schemas for Federal VA Lighthouse Sandbox APIs (v1 camelCase & v2 snake_case)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

BENEFITS_REFERENCE_DATASETS: tuple[str, ...] = (
    "service-branches",
    "disabilities",
    "contention-types",
    "treatment-centers",
    "intake-sites",
    "states",
    "countries",
    "military-pay-types",
    "special-circumstances",
)

VAProvider = Literal["verification", "claims"]


class TelemetryMetadata(BaseModel):
    """Empirical HTTP telemetry captured from every live VA Lighthouse Sandbox call."""

    target_url: str
    method: str
    http_status: int
    latency_ms: float
    rate_limit_limit: str | None = None
    rate_limit_remaining: str | None = None
    retry_after: str | None = None
    cache_hit: bool = False
    timestamp_utc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class LiveApiEnvelope(BaseModel):
    """Uniform empirical response envelope — never fabricates VA payloads."""

    ok: bool
    telemetry: TelemetryMetadata
    data: Any | None = None
    error: dict[str, Any] | None = None


class VeteranConfirmationRequest(BaseModel):
    """Exact camelCase request body required by POST /services/veteran-confirmation/v1/status."""

    model_config = ConfigDict(extra="forbid")

    firstName: str = Field(..., min_length=1)
    lastName: str = Field(..., min_length=1)
    birthDate: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    streetAddressLine1: str = Field(..., min_length=1)
    city: str = Field(..., min_length=1)
    state: str = Field(..., min_length=2, max_length=2)
    zipCode: str = Field(..., pattern=r"^\d{5}(-\d{4})?$")
    country: str = Field(default="USA", min_length=2)

    middleName: str | None = None
    gender: Literal["M", "F"] | None = None
    streetAddressLine2: str | None = None
    streetAddressLine3: str | None = None
    homePhoneNumber: str | None = None
    mothersMaidenName: str | None = None
    birthPlaceCity: str | None = None
    birthPlaceState: str | None = None
    birthPlaceCountry: str | None = None


class DemographicMatchV2Request(BaseModel):
    """Exact snake_case request body (with `zipcode`, no underscore) for Verification v2 POST endpoints."""

    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(..., min_length=1)
    last_name: str = Field(..., min_length=1)
    birth_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    street_address_line1: str = Field(..., min_length=1)
    city: str = Field(..., min_length=1)
    zipcode: str = Field(..., pattern=r"^\d{5}(-\d{4})?$")
    country: str = Field(default="USA", min_length=2)

    state: str | None = None
    middle_name: str | None = None
    street_address_line2: str | None = None
    street_address_line3: str | None = None


class DocumentUploadMetadata(BaseModel):
    """Verified metadata schema for Benefits Intake API v1 multipart upload."""

    model_config = ConfigDict(extra="forbid")

    veteranFirstName: str = Field(..., min_length=1)
    veteranLastName: str = Field(..., min_length=1)
    fileNumber: str = Field(..., pattern=r"^\d{8,9}$")
    zipCode: str = Field(..., pattern=r"^\d{5}(-\d{4})?$")
    source: str = Field(default="IDVA Unified Care Portal Sandbox")
    docType: str = Field(default="21-526EZ")
    businessLine: str = Field(default="CMP")
