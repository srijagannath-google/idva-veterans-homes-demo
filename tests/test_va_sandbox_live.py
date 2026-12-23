"""Opt-in live Federal VA Lighthouse Sandbox integration tests (RUN_LIVE_VA_TESTS=1)."""

from __future__ import annotations

import os

import pytest

from app.config import Settings
from app.services.va_sandbox.ccg_oauth import fetch_ccg_access_token
from app.services.va_sandbox.client import VASandboxClient
from app.services.va_sandbox.models import (
    DemographicMatchV2Request,
    DocumentUploadMetadata,
    VeteranConfirmationRequest,
)
from app.services.va_sandbox.tier1_services import (
    BenefitsIntakeService,
    BenefitsReferenceDataService,
    VeteranConfirmationService,
)
from app.services.va_sandbox.tier2_services import ServiceHistoryEligibilityService

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.getenv("RUN_LIVE_VA_TESTS", "").strip() != "1",
        reason="Set RUN_LIVE_VA_TESTS=1 with real VA sandbox keys to run live sandbox-api.va.gov tests.",
    ),
]


@pytest.mark.asyncio
async def test_live_veteran_confirmation_alfredo_armstrong() -> None:
    settings = Settings(DEMO_MODE="LIVE")
    if not settings.va_confirmation_api_key:
        pytest.skip("VA_CONFIRMATION_API_KEY not set")
    svc = VeteranConfirmationService(settings, VASandboxClient(settings))
    env = await svc.confirm_status(
        VeteranConfirmationRequest(
            firstName="Alfredo",
            lastName="Armstrong",
            birthDate="1993-06-08",
            streetAddressLine1="17020 Tortoise St",
            city="Round Rock",
            state="TX",
            zipCode="78664",
        )
    )
    assert env.ok is True
    assert env.telemetry.http_status == 200
    assert env.telemetry.latency_ms > 0


@pytest.mark.asyncio
async def test_live_benefits_reference_service_branches() -> None:
    settings = Settings(DEMO_MODE="LIVE")
    if not settings.va_reference_data_api_key:
        pytest.skip("VA_REFERENCE_DATA_API_KEY not set")
    svc = BenefitsReferenceDataService(settings, VASandboxClient(settings))
    env = await svc.get_dataset("service-branches", page=1, page_size=10, bypass_cache=True)
    assert env.ok is True
    assert env.telemetry.http_status == 200
    assert env.telemetry.cache_hit is False


@pytest.mark.asyncio
async def test_live_benefits_intake_upload_and_status_poll() -> None:
    settings = Settings(DEMO_MODE="LIVE")
    if not settings.va_benefits_intake_api_key:
        pytest.skip("VA_BENEFITS_INTAKE_API_KEY not set")
    svc = BenefitsIntakeService(settings, VASandboxClient(settings))
    upload = await svc.upload_document(
        DocumentUploadMetadata(
            veteranFirstName="Alfredo",
            veteranLastName="Armstrong",
            fileNumber="796123456",
            zipCode="78664",
        )
    )
    assert upload["ok"] is True
    assert upload["guid"]
    status = await svc.get_upload_status(upload["guid"])
    assert status.ok is True
    assert status.telemetry.http_status == 200


@pytest.mark.asyncio
async def test_live_ccg_service_history_and_disability_rating() -> None:
    settings = Settings(DEMO_MODE="LIVE")
    if not settings.va_credentials_readiness()["tier2_verification_ccg"]:
        pytest.skip("VA CCG credentials not set")
    client = VASandboxClient(settings)
    token, _ = await fetch_ccg_access_token(settings, client)
    svc = ServiceHistoryEligibilityService(settings, client)
    res = await svc.get_ccg_veteran_profile(
        DemographicMatchV2Request(
            first_name="Alfredo",
            last_name="Armstrong",
            birth_date="1993-06-08",
            street_address_line1="17020 Tortoise St",
            city="Round Rock",
            state="TX",
            zipcode="78664",
        ),
        token,
    )
    assert res["ok"] is True
    assert res["status"]["telemetry"]["http_status"] == 200
    assert res["service_history"]["telemetry"]["http_status"] == 200
    assert res["disability_rating"]["telemetry"]["http_status"] == 200
    assert res["enrolled_benefits"]["telemetry"]["http_status"] == 200
    assert res["idva_fee_exemption"]["evaluated"] is True


@pytest.mark.asyncio
async def test_live_intake_enrich_raymond_smith_verifies_va_and_prepopulates_fhir() -> None:
    from fastapi.testclient import TestClient

    from app.config import reset_settings_cache
    from app.main_studio import app as studio_app

    reset_settings_cache()
    client = TestClient(studio_app)
    resp = client.post(
        "/api/va/intake/enrich",
        json={"applicant_name": "Raymond Smith"},
    )
    assert resp.status_code == 200
    body = resp.json()
    enrich = body.get("va_live_enrichment")
    assert enrich is not None
    assert enrich["ok"] is True
    assert enrich["applicant_name"] == "Raymond Smith"
    assert enrich["confirmation_status"] == "CONFIRMED"
    assert enrich["combined_disability_rating"] == 40
    assert len(enrich["clinical_fhir"]["active_conditions"]) > 0
    assert len(enrich["clinical_fhir"]["active_medications"]) > 0

    staging = body["state"]["intake_staging"]
    assert staging["full_name"] == "Raymond Smith"
    assert "Hypertension" in staging["diagnosis"]
    assert staging["rule_signals"]["active_duty_verified"] is True
    assert staging["rule_signals"]["va_rating_pct"] == 40
