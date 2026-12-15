"""Opt-in LIVE integration tests (`pytest -m live`) against real GCP & Gemini API endpoints.

Requires active gcloud ADC + GEMINI_API_KEY + DEMO_MODE=LIVE + provisioned sandbox resources.
Never fakes or stubs live results.
"""

from __future__ import annotations

import pytest

from app.config import DEMO_ROOT, get_settings
from app.services.decisions_service import DecisionsService
from app.services.docai_service import DocAIService
from app.services.guardrail_service import GuardrailService
from app.services.stt_service import STTService


@pytest.mark.live
def test_live_document_ai_dlp_and_decisions_sequential_pipeline() -> None:
    settings = get_settings()
    assert settings.demo_mode.upper() == "LIVE", "Set DEMO_MODE=LIVE to run live integration tests"

    fax_pdf = DEMO_ROOT / "fixtures" / "generated" / "hines_discharge_fax.pdf"
    docai = DocAIService(settings)
    guardrails = GuardrailService(settings)
    decisions = DecisionsService(settings)

    ocr = docai.process_pages_1_and_2(fax_pdf)
    assert ocr["pages_sent_to_ocr"] == 2
    assert ocr["polst_page_isolated"] is True
    assert ocr["ocr_findings"]["carvedilol_flag"]["flagged"] is True

    # Cloud DLP text + pixel redaction
    redacted_text = guardrails.deidentify_text(ocr["raw_text"])
    assert "900-00-1234" not in redacted_text
    redacted_p1 = guardrails.redact_image_bytes(ocr["page_1_png_bytes"])
    assert redacted_p1[:8] == b"\x89PNG\r\n\x1a\n"

    # Gemini Decisions API on DLP-redacted text only
    dec = decisions.score_intake(redacted_text)
    assert dec["scores"]["carvedilol_dose_needs_scan_check"] >= 0.5
    assert dec["total_output_tokens"] is not None


@pytest.mark.live
def test_live_stt_v2_medical_dictation_on_synthetic_rn_clip() -> None:
    settings = get_settings()
    assert settings.demo_mode.upper() == "LIVE"
    rn_wav = DEMO_ROOT / "fixtures" / "generated" / "rn_bedside_dictation_18s.wav"
    assert rn_wav.exists(), "Run fixtures/generate_fixtures.py --tts first"

    out = STTService(settings).transcribe_medical_dictation(rn_wav.read_bytes())
    lower = out["transcript"].lower()
    assert out["model"] == "medical_dictation"
    assert "unsteady" in lower
    assert "restroom" in lower or "bathroom" in lower
