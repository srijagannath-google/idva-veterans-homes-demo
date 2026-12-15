"""FastAPI TestClient contract tests for split `main_a2a` & `main_studio`, POLST isolation, and SQLite state."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import DEMO_ROOT, Settings, reset_settings_cache
from app.main_a2a import app as a2a_app
from app.main_studio import app as studio_app
from app.services.docai_service import split_pdf_pages_1_2_only
from app.services.live_ws_proxy import build_live_translate_config
from app.services.replay_service import ReplayIntegrityError, ReplayService


@pytest.fixture()
def isolated_replay_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    db_path = tmp_path / "test_state.db"
    cap_dir = tmp_path / "captures"
    cap_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEMO_MODE", "REPLAY")
    monkeypatch.setenv("DEMO_STORY_NOW", "2027-01-13T20:30:00-06:00")
    monkeypatch.setenv("OFFLINE_SQLITE_PATH", str(db_path))
    monkeypatch.setenv("CAPTURES_DIR", str(cap_dir))
    reset_settings_cache()
    yield cap_dir
    reset_settings_cache()


def test_polst_page_3_strictly_isolated_during_pdf_split() -> None:
    fax_pdf = DEMO_ROOT / "fixtures" / "generated" / "hines_discharge_fax.pdf"
    assert fax_pdf.exists(), "Run fixtures/generate_fixtures.py first"
    split = split_pdf_pages_1_2_only(fax_pdf)
    assert split["source_page_count"] == 3
    assert split["pages_sent_to_ocr"] == 2
    assert split["polst_page_isolated"] is True
    assert split["page_1_png_bytes"][:8] == b"\x89PNG\r\n\x1a\n"
    assert split["page_2_png_bytes"][:8] == b"\x89PNG\r\n\x1a\n"


def test_live_translate_always_pins_preset_voices_both_directions() -> None:
    settings = Settings(DEMO_MODE="REPLAY", LIVE_TRANSLATE_VOICE_ES="Aoede", LIVE_TRANSLATE_VOICE_EN="Kore")
    cfg_es = build_live_translate_config("es", settings)
    cfg_en = build_live_translate_config("en", settings)

    assert cfg_es.translation_config.target_language_code == "es"
    assert cfg_es.translation_config.echo_target_language is True
    assert cfg_es.speech_config.voice_config.prebuilt_voice_config.voice_name == "Aoede"

    assert cfg_en.translation_config.target_language_code == "en"
    assert cfg_en.translation_config.echo_target_language is True
    assert cfg_en.speech_config.voice_config.prebuilt_voice_config.voice_name == "Kore"


def test_end_to_end_cross_tab_story_lifecycle_and_idempotent_reset(isolated_replay_env: Path) -> None:
    a2a_client = TestClient(a2a_app)
    studio_client = TestClient(studio_app)

    # 1. Health & Agent Cards
    assert a2a_client.get("/healthz").json()["service"] == "idva-a2a"
    assert studio_client.get("/healthz").json()["service"] == "idva-studio"
    assert a2a_client.get("/a2a/executive/.well-known/agent.json").status_code == 200
    assert a2a_client.get("/a2a/care/.well-known/agent.json").status_code == 200

    # Baseline VA survey binder starts at 6 Located / 5 Pending
    state0 = studio_client.get("/api/state").json()
    assert state0["survey_binder"]["located_count"] == 6
    assert state0["survey_binder"]["pending_count"] == 5

    # 2. Moment 02: Nurse confirms Carvedilol 12.5 mg via A2A Care Companion RPC
    rpc_confirm = a2a_client.post(
        "/a2a/care",
        json={
            "jsonrpc": "2.0",
            "id": "req-1",
            "method": "message/send",
            "params": {
                "message": {
                    "parts": [{"kind": "data", "data": {"userAction": {"name": "confirm_carvedilol_dose", "context": {}}}}]
                }
            },
        },
    )
    assert rpc_confirm.status_code == 200
    assert studio_client.get("/api/state").json()["survey_binder"]["located_count"] == 7

    # 3. Moment 03: Bedside draft + blocked sign-off (missing RN fields) -> then valid RN sign-off
    transcript = (
        "Ray Delgado, room 214, evening check. Resting quietly after dinner, drank half his fluids, "
        "no new medication changes tonight, did appear slightly unsteady walking to the restroom."
    )
    draft_resp = studio_client.post("/api/moment03/draft-sbar", json={"transcript_text": transcript})
    assert draft_resp.status_code == 200
    draft_data = draft_resp.json()
    assert draft_data["conflict"]["conflict_detected"] is True
    assert draft_data["conflict"]["span_coverage_passed"] is True

    blocked = studio_client.post(
        "/api/moment03/sign-sbar",
        json={
            "rn_assessment": "",
            "rn_recommendation": "",
            "provider_notified_name": "",
            "provider_notified_time": "",
            "conflict_acknowledged": False,
            "draft_text": draft_data["draft"]["situation"],
            "transcript_text": transcript,
        },
    )
    assert blocked.status_code == 422

    signed = studio_client.post(
        "/api/moment03/sign-sbar",
        json={
            "rn_assessment": "High fall risk post-Tamsulosin + -34 mmHg orthostatic drop.",
            "rn_recommendation": "Assisted ambulation, fall mat, on-call MD notified for dose review.",
            "provider_notified_name": "Dr. M. Patel",
            "provider_notified_time": "20:36 CST",
            "conflict_acknowledged": True,
            "draft_text": draft_data["draft"]["situation"],
            "transcript_text": transcript,
        },
    )
    assert signed.status_code == 200
    assert signed.json()["survey_binder"]["located_count"] == 8

    # 4. Moment 04: Log approved bilingual wellness call to Carmen -> Survey Binder hits 9 of 11!
    call_resp = studio_client.post("/api/moment04/log-call", json={})
    assert call_resp.status_code == 200
    assert call_resp.json()["survey_binder"]["located_count"] == 9
    assert call_resp.json()["survey_binder"]["pending_count"] == 2

    # 5. Moment 06: Director CANNOT pause Carmen's bill; Business Office CAN!
    dir_attempt = studio_client.post(
        "/api/a2ui/action",
        json={"agent": "executive", "event_name": "pause_carmen_bill", "role": "DIRECTOR"},
    )
    assert "RBAC BLOCKED" in dir_attempt.json()["summary_text"]
    assert studio_client.get("/api/state").json()["benefit_alert"]["billing_status"] == "ACTIVE_NEEDS_PAUSE"

    biz_attempt = studio_client.post(
        "/api/a2ui/action",
        json={"agent": "executive", "event_name": "pause_carmen_bill", "role": "BUSINESS_OFFICE"},
    )
    assert biz_attempt.status_code == 200
    assert studio_client.get("/api/state").json()["benefit_alert"]["billing_status"] == "PAUSED_NOTICE_QUEUED"

    # 6. 1-Click Reset is idempotent and restores exact Moment 01 baseline
    reset1 = studio_client.post("/api/demo/reset")
    reset2 = studio_client.post("/api/demo/reset")
    assert reset1.status_code == 200 and reset2.status_code == 200
    after_reset = studio_client.get("/api/state").json()
    assert after_reset["survey_binder"]["located_count"] == 6
    assert after_reset["benefit_alert"]["billing_status"] == "ACTIVE_NEEDS_PAUSE"


def test_replay_service_honest_missing_capture_and_sha256_tamper_detection(isolated_replay_env: Path) -> None:
    studio_client = TestClient(studio_app)
    # Without live capture recorded yet, Moment 02 intake ALSO reports honest AWAITING_LIVE_CAPTURE
    intake_resp = studio_client.get("/api/a2ui/care?view=intake")
    assert intake_resp.status_code == 200
    assert intake_resp.json()["intake_capture_status"] == "AWAITING_LIVE_CAPTURE"

    # Without live capture recorded yet, STT replay returns explicit 424 AWAITING_LIVE_CAPTURE (zero mocking!)
    r = studio_client.post("/api/moment03/transcribe?use_sample_clip=true")
    assert r.status_code == 424
    assert r.json()["status"] == "AWAITING_LIVE_CAPTURE"

    # Write a SHA-256 verified artifact into tmp_path captures dir and confirm clean load + tamper detection
    sample_file = isolated_replay_env / "moment03_stt.json"
    sample_bytes = json.dumps({"transcript": "Verified capture sample", "model": "medical_dictation", "confidence": 0.96}).encode("utf-8")
    sample_file.write_bytes(sample_bytes)
    digest = hashlib.sha256(sample_bytes).hexdigest()
    (isolated_replay_env / "manifest.json").write_text(
        json.dumps(
            {
                "captured_at_utc": "2027-01-12T18:00:00Z",
                "files_sha256": {"moment03_stt.json": digest},
            }
        )
    )

    ok_resp = studio_client.post("/api/moment03/transcribe?use_sample_clip=true")
    assert ok_resp.status_code == 200
    assert ok_resp.json()["source"] == "OFFLINE_GOLDEN_CAPTURE"

    # Tamper with file -> ReplayService MUST raise ReplayIntegrityError
    sample_file.write_text('{"transcript": "tampered"}')
    svc = ReplayService(Settings(DEMO_MODE="REPLAY", CAPTURES_DIR=str(isolated_replay_env)))
    with pytest.raises(ReplayIntegrityError):
        svc.load_verified_json("moment03_stt.json")
