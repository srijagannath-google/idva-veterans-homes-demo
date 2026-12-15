"""Capture authentic live GCP + Gemini API responses for explicit Offline Wi-Fi Replay.

Runs real live calls against Google Cloud & Gemini endpoints and saves raw JSON outputs,
redacted fax crops, A2UI surfaces, and a SHA-256 manifest.json into captures/latest/.
Never writes synthetic mock results; fails loudly if any live endpoint fails.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from app.services.decisions_service import DecisionsService
from app.services.docai_service import DocAIService
from app.services.guardrail_service import GuardrailService
from app.services.store_service import SQLiteStateStore
from app.services.stt_service import STTService

ROOT = Path(__file__).resolve().parent.parent


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def main() -> None:
    settings = get_settings()
    if settings.demo_mode.upper() != "LIVE":
        raise SystemExit("capture_live_golden.py must run with DEMO_MODE=LIVE against real APIs.")

    out_dir = Path(settings.captures_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    captured_files: dict[str, str] = {}

    # 1. Capture Moment 02 sequential pipeline (Pages 1-2 OCR -> DLP text+image -> Decisions)
    docai = DocAIService(settings)
    guardrails = GuardrailService(settings)
    decisions = DecisionsService(settings)

    fax_pdf = ROOT / "fixtures" / "generated" / "hines_discharge_fax.pdf"
    ocr_result = docai.process_pages_1_and_2(fax_pdf)
    redacted_text = guardrails.deidentify_text(ocr_result["raw_text"])
    redacted_p1_bytes = guardrails.redact_image_bytes(ocr_result["page_1_png_bytes"])
    redacted_p2_bytes = guardrails.redact_image_bytes(ocr_result["page_2_png_bytes"])
    (out_dir / "fax_page_1_redacted.png").write_bytes(redacted_p1_bytes)
    (out_dir / "fax_page_2_redacted.png").write_bytes(redacted_p2_bytes)
    (out_dir / "carvedilol_crop.png").write_bytes(ocr_result["smudge_crop_png_bytes"])

    intake_decisions = decisions.score_intake(redacted_text)
    intake_payload = {
        "redacted_text": redacted_text,
        "ocr_findings": ocr_result["ocr_findings"],
        "decisions": intake_decisions,
    }
    (out_dir / "moment02_intake.json").write_text(json.dumps(intake_payload, indent=2))

    # 2. Capture Moment 03 STT V2 medical_dictation on synthetic RN clip
    rn_wav = ROOT / "fixtures" / "generated" / "rn_bedside_dictation_18s.wav"
    if rn_wav.exists():
        stt = STTService(settings)
        stt_out = stt.transcribe_medical_dictation(rn_wav.read_bytes())
        (out_dir / "moment03_stt.json").write_text(json.dumps(stt_out, indent=2))

    # 3. Capture Q&A Model Armor + DLP live guardrail proof
    ma_out = guardrails.run_live_guardrail_proof()
    (out_dir / "guardrail_proof.json").write_text(json.dumps(ma_out, indent=2))

    # 4. Initialize clean local SQLite replay state matching DEMO_STORY_NOW
    sqlite_store = SQLiteStateStore(settings.offline_sqlite_path, settings.demo_story_now)
    sqlite_store.reset_state()

    for fp in sorted(out_dir.iterdir()):
        if fp.is_file() and fp.name != "manifest.json":
            captured_files[fp.name] = _sha256(fp)

    manifest = {
        "captured_at_utc": datetime.now(UTC).isoformat(),
        "gcp_project_id": settings.gcp_project_id,
        "story_now": settings.demo_story_now,
        "models": {
            "stt": settings.stt_medical_model,
            "decisions": settings.decisions_model,
            "enterprise_gemini": settings.enterprise_gemini_model,
            "live": settings.live_model,
            "live_translate": settings.live_translate_model,
        },
        "files_sha256": captured_files,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Captured {len(captured_files)} authentic live artifacts into {out_dir}")


if __name__ == "__main__":
    main()
