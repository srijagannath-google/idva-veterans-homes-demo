"""Unit tests for Federal VA Lighthouse Sandbox schemas, PKCE S256, OAuth URLs, rate limiter & routes."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, reset_settings_cache
from app.main_studio import app as studio_app
from app.services.va_sandbox.client import MAX_ALLOWED_VA_RPM, AsyncRateLimiter
from app.services.va_sandbox.models import (
    DemographicMatchV2Request,
    DocumentUploadMetadata,
    LiveApiEnvelope,
    TelemetryMetadata,
    VeteranConfirmationRequest,
)
from app.services.va_sandbox.pkce_oauth import (
    build_authorization_url,
    compute_s256_challenge,
    generate_code_verifier,
    get_provider_oauth_config,
)
from app.services.va_sandbox.tier2_services import evaluate_idva_fee_exemption_from_va_rating
from app.services.va_sandbox.token_store import VAOAuthTokenStore


def test_veteran_confirmation_v1_uses_exact_camelcase_and_v2_uses_snake_case_zipcode() -> None:
    v1 = VeteranConfirmationRequest(
        firstName="Alfredo",
        lastName="Armstrong",
        birthDate="1993-06-08",
        streetAddressLine1="17020 Tortoise St",
        city="Round Rock",
        state="TX",
        zipCode="78664",
    )
    d1 = v1.model_dump(exclude_none=True)
    assert set(d1.keys()) == {
        "firstName",
        "lastName",
        "birthDate",
        "streetAddressLine1",
        "city",
        "state",
        "zipCode",
        "country",
    }

    v2 = DemographicMatchV2Request(
        first_name="Alfredo",
        last_name="Armstrong",
        birth_date="1993-06-08",
        street_address_line1="17020 Tortoise St",
        city="Round Rock",
        zipcode="78664",
    )
    d2 = v2.model_dump(exclude_none=True)
    assert "zipcode" in d2
    assert "zip_code" not in d2
    assert d2["first_name"] == "Alfredo"

    doc_meta = DocumentUploadMetadata(
        veteranFirstName="Alfredo",
        veteranLastName="Armstrong",
        fileNumber="796123456",
        zipCode="78664",
    )
    assert doc_meta.model_dump()["fileNumber"] == "796123456"


def test_pkce_s256_and_dual_issuer_oauth_authorization_urls() -> None:
    verifier = generate_code_verifier()
    challenge = compute_s256_challenge(verifier)
    expected = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    assert challenge == expected
    assert "=" not in challenge

    settings = Settings(
        DEMO_MODE="LIVE",
        OAUTH_REDIRECT_BASE_URL="https://idva-studio.example.run.app/",
        VA_VERIFICATION_CLIENT_ID="ver-client-123",
        VA_VERIFICATION_CLIENT_SECRET="ver-secret",
        VA_CLAIMS_CLIENT_ID="claims-client-456",
        VA_CLAIMS_CLIENT_SECRET="claims-secret",
    )

    ver_cfg = get_provider_oauth_config(settings, "verification")
    claims_cfg = get_provider_oauth_config(settings, "claims")
    assert ver_cfg.redirect_uri == "https://idva-studio.example.run.app/auth/va/verification/callback"
    assert claims_cfg.redirect_uri == "https://idva-studio.example.run.app/auth/va/claims/callback"

    ver_url = urlparse(build_authorization_url(ver_cfg, state="st-1", code_challenge=challenge))
    ver_qs = parse_qs(ver_url.query)
    assert "/oauth2/veteran-verification/v1/authorization" in ver_url.path
    assert ver_qs["code_challenge_method"] == ["S256"]
    assert ver_qs["redirect_uri"] == [ver_cfg.redirect_uri]
    assert "disability_rating.read" in ver_qs["scope"][0]

    claims_url = urlparse(build_authorization_url(claims_cfg, state="st-2", code_challenge=challenge))
    claims_qs = parse_qs(claims_url.query)
    assert "/oauth2/claims/v1/authorization" in claims_url.path
    assert claims_qs["scope"] == ["openid profile offline_access claim.read"]


@pytest.mark.asyncio
async def test_rate_limiter_caps_at_50_rpm() -> None:
    limiter = AsyncRateLimiter(max_per_minute=120, window_seconds=1.0)
    assert limiter.max_per_minute == MAX_ALLOWED_VA_RPM
    for _ in range(5):
        await limiter.acquire()


def test_token_store_single_use_state_and_token_isolation(tmp_path: Path) -> None:
    settings = Settings(
        DEMO_MODE="REPLAY",
        STATE_STORE_BACKEND="sqlite",
        OFFLINE_SQLITE_PATH=str(tmp_path / "va_oauth_test.db"),
    )
    store = VAOAuthTokenStore(settings)

    store.save_pending_state(
        state="csrf-state-1",
        session_id="sess-abc12345",
        provider="verification",
        code_verifier="verifier-xyz",
        redirect_uri="http://localhost:8080/auth/va/verification/callback",
    )
    # Wrong session_id must fail and consume state
    assert store.consume_pending_state(
        state="csrf-state-1", session_id="other-session", provider="verification"
    ) is None
    # Replay must fail
    assert store.consume_pending_state(
        state="csrf-state-1", session_id="sess-abc12345", provider="verification"
    ) is None

    # Save and inspect non-secret status
    store.save_tokens(
        session_id="sess-abc12345",
        provider="verification",
        access_token="secret-bearer-token",
        expires_in=600,
    )
    status = store.get_connection_status(session_id="sess-abc12345")
    assert status["verification"]["connected"] is True
    assert "secret-bearer-token" not in str(status)
    assert store.get_access_token(session_id="sess-abc12345", provider="verification") == "secret-bearer-token"

    store.clear_tokens(session_id="sess-abc12345", provider="verification")
    assert store.get_access_token(session_id="sess-abc12345", provider="verification") is None


def test_38_cfr_51_41_fee_exemption_from_va_disability_rating() -> None:
    meta = TelemetryMetadata(
        target_url="https://sandbox-api.va.gov/services/veteran_verification/v2/disability_rating",
        method="GET",
        http_status=200,
        latency_ms=142.5,
    )
    env_80 = LiveApiEnvelope(
        ok=True,
        telemetry=meta,
        data={"data": {"attributes": {"combined_disability_rating": 80, "combined_effective_date": "2020-01-01"}}},
    )
    res_80 = evaluate_idva_fee_exemption_from_va_rating(env_80)
    assert res_80["exempt_from_monthly_maintenance_fee"] is True
    assert "$0/month" in res_80["summary"]

    env_40 = LiveApiEnvelope(
        ok=True,
        telemetry=meta,
        data={"data": {"attributes": {"combined_disability_rating": 40}}},
    )
    res_40 = evaluate_idva_fee_exemption_from_va_rating(env_40)
    assert res_40["exempt_from_monthly_maintenance_fee"] is False


def test_va_auth_status_and_healthz_expose_callbacks_and_booleans_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DEMO_MODE", "REPLAY")
    monkeypatch.setenv("OFFLINE_SQLITE_PATH", str(tmp_path / "studio_va.db"))
    monkeypatch.setenv("OAUTH_REDIRECT_BASE_URL", "http://localhost:8080")
    reset_settings_cache()

    client = TestClient(studio_app)
    hz = client.get("/healthz")
    assert hz.status_code == 200
    assert "va_sandbox" in hz.json()

    st = client.get("/auth/va/status")
    assert st.status_code == 200
    body = st.json()
    assert body["callbacks"]["verification"] == "http://localhost:8080/auth/va/verification/callback"
    assert body["callbacks"]["claims"] == "http://localhost:8080/auth/va/claims/callback"
    assert (
        body["sandbox_access_forms"]["service_history_eligibility"]
        == "https://developer.va.gov/explore/api/veteran-service-history-and-eligibility/sandbox-access"
    )

    # In REPLAY mode, Tier 1 endpoint must fail fast with 503 (zero silent mock)
    resp = client.post(
        "/api/va/tier1/veteran-confirmation",
        json={
            "firstName": "Alfredo",
            "lastName": "Armstrong",
            "birthDate": "1993-06-08",
            "streetAddressLine1": "17020 Tortoise St",
            "city": "Round Rock",
            "state": "TX",
            "zipCode": "78664",
        },
    )
    assert resp.status_code == 503

    ccg_resp = client.post(
        "/api/va/ccg/veteran-profile",
        json={
            "first_name": "Alfredo",
            "last_name": "Armstrong",
            "birth_date": "1993-06-08",
            "street_address_line1": "17020 Tortoise St",
            "city": "Round Rock",
            "state": "TX",
            "zipcode": "78664",
        },
    )
    assert ccg_resp.status_code == 503
    reset_settings_cache()


def test_ccg_jwk_generation_and_rs256_jwt_assertion_verifies_with_public_key() -> None:
    import json

    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    from app.services.va_sandbox.ccg_oauth import build_ccg_client_assertion
    from scripts.generate_va_ccg_jwk import generate_rsa_jwk_pair

    pem_bytes, jwk = generate_rsa_jwk_pair(kid="test-kid-1")
    assert jwk["kty"] == "RSA"
    assert jwk["alg"] == "RS256"
    assert jwk["use"] == "sig"
    assert jwk["kid"] == "test-kid-1"
    assert jwk["n"] and jwk["e"]

    priv_key = serialization.load_pem_private_key(pem_bytes, password=None)
    token = build_ccg_client_assertion(
        client_id="va-ccg-client-999",
        audience="https://sandbox-api.va.gov/oauth2/veteran-verification/system/v1/token",
        private_key=priv_key,  # type: ignore[arg-type]
        key_id="test-kid-1",
        ttl_seconds=600,  # Must be capped at <= 300s per VA spec
    )
    parts = token.split(".")
    assert len(parts) == 3

    def _b64dec(seg: str) -> bytes:
        return base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4))

    header = json.loads(_b64dec(parts[0]))
    claims = json.loads(_b64dec(parts[1]))
    sig = _b64dec(parts[2])

    assert header == {"alg": "RS256", "typ": "JWT", "kid": "test-kid-1"}
    assert claims["iss"] == "va-ccg-client-999"
    assert claims["sub"] == "va-ccg-client-999"
    assert claims["exp"] - claims["iat"] <= 300
    assert claims["jti"]

    # Cryptographically verify RS256 signature with the public key
    priv_key.public_key().verify(
        sig,
        f"{parts[0]}.{parts[1]}".encode("ascii"),
        padding.PKCS1v15(),
        hashes.SHA256(),
    )


def test_detect_veteran_name_in_intake_speech() -> None:
    from app.services.va_sandbox.intake_orchestrator import detect_veteran_name_in_text

    assert detect_veteran_name_in_text("My father is Raymond Smith and he served in the Army") == "Raymond Smith"
    assert detect_veteran_name_in_text("the veteran name is Raymond, uh, Smith") == "Raymond Smith"
    assert detect_veteran_name_in_text("the veteran name is uh raymond smith") == "Raymond Smith"
    assert detect_veteran_name_in_text("Raymond uh") is None
    assert detect_veteran_name_in_text("Applying for Alfredo Armstrong") == "Alfredo Armstrong"
    assert detect_veteran_name_in_text("What are the visiting hours at Quincy?") is None


def test_valorcare_intake_turn_strips_uh_filler_and_captures_raymond_smith(tmp_path: Path) -> None:
    from app.services.store_service import build_state_store
    from app.services.valorcare_service import ValorCareService

    settings = Settings(
        DEMO_MODE="REPLAY",
        STATE_STORE_BACKEND="sqlite",
        OFFLINE_SQLITE_PATH=str(tmp_path / "voice_name_test.db"),
    )
    vc = ValorCareService(settings, build_state_store(settings))

    # First ensure "Raymond uh" does NOT overwrite full_name with "Uh, Raymond"
    vc.process_intake_conversation_turn(
        speaker="family",
        text="the veteran name is Raymond uh",
        language="en",
        auto_respond=False,
    )
    st1 = vc.get_full_state()["intake_staging"]
    assert "Uh" not in st1["full_name"]

    # Now verify "the veteran name is Raymond, uh, Smith" records cleanly as "Smith, Raymond"
    vc.process_intake_conversation_turn(
        speaker="family",
        text="the veteran name is Raymond, uh, Smith",
        language="en",
        auto_respond=False,
    )
    st2 = vc.get_full_state()["intake_staging"]
    assert st2["full_name"] == "Smith, Raymond"


def test_spoken_vs_va_discrepancy_highlighting(tmp_path: Path) -> None:
    from app.services.store_service import build_state_store
    from app.services.valorcare_service import ValorCareService

    settings = Settings(
        DEMO_MODE="REPLAY",
        STATE_STORE_BACKEND="sqlite",
        OFFLINE_SQLITE_PATH=str(tmp_path / "va_discrepancy_test.db"),
    )
    vc = ValorCareService(settings, build_state_store(settings))

    vc.process_intake_conversation_turn(
        speaker="family",
        text="The veteran name is Raymond Smith. He served in the Navy, has an 80% VA disability rating, and takes no medications.",
        language="en",
        auto_respond=False,
    )
    res = vc.apply_va_live_enrichment(
        {
            "ok": True,
            "applicant_name": "Raymond Smith",
            "confirmation_status": "CONFIRMED",
            "service_history": {"branch": "Army", "summary": "Army • 2005–2009 • Honorable"},
            "combined_disability_rating": 40,
            "clinical_fhir": {
                "patient_icn": "32000225",
                "active_conditions": ["Hypertension", "Diabetes"],
                "active_medications": ["Metformin 500 MG", "Hydrochlorothiazide 25 MG"],
                "allergies": [],
                "immunizations": ["Influenza"],
            },
            "badges": ["VA Title 38 Confirmed (Live)"],
        }
    )
    fields = {d["field"] for d in res["va_discrepancies"]}
    assert "VA Disability Rating" in fields
    assert "Branch of Service" in fields
    assert "Active Medications (VA FHIR)" in fields


def test_poa_contact_turn_never_overwrites_veteran_name(tmp_path: Path) -> None:
    from app.services.store_service import build_state_store
    from app.services.valorcare_service import ValorCareService

    settings = Settings(
        DEMO_MODE="REPLAY",
        STATE_STORE_BACKEND="sqlite",
        OFFLINE_SQLITE_PATH=str(tmp_path / "poa_guard_test.db"),
    )
    vc = ValorCareService(settings, build_state_store(settings))

    # Turn 1: capture Veteran's name
    vc.process_intake_conversation_turn(
        speaker="family",
        text="The veteran name is Raymond Smith.",
        language="en",
        auto_respond=False,
    )
    assert vc.get_full_state()["intake_staging"]["full_name"] == "Smith, Raymond"

    # Simulate guide advancing to the Family Contact / POA question
    raw_state = vc._load_state()
    raw_state["intake_staging"]["last_asked_step"] = "poa_contact"
    vc._save_state(raw_state)

    # Turn 2: answer POA question with spouse's name ("My wife is Carmen Smith")
    vc.process_intake_conversation_turn(
        speaker="family",
        text="My wife is Carmen Smith and her phone is 217-555-0194.",
        language="en",
        auto_respond=False,
    )
    st_after = vc.get_full_state()["intake_staging"]
    assert st_after["full_name"] == "Smith, Raymond"
    assert "Carmen" not in st_after["full_name"]
