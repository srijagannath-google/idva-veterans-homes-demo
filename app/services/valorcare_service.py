"""Unified IDVA ValorCare state management & clinical/general workflow service.

Connects all 7 ValorCare screens (Home, Veteran Intake, Veteran Census, Shift Handoff,
Med Pass eMAR, Care Rounding & Vitals, Executive View) plus the Floating ValorCare AI
Assistant so every action persists in SQLite and flows across every screen in real time.

Model Routing (when DEMO_MODE=LIVE):
  - Medical tasks (document parsing, nurse dictation, SBAR structuring, bedside rounding
    extraction, clinical nursing Q&A): MedGemma 2 (`settings.medgemma_model`)
  - Smaller / general tasks (family/veteran/executive assistant, policy comparisons,
    bilingual summaries): Gemini 3.8 Flash (`settings.enterprise_gemini_model`)
  - Live conversational voice: Gemini 4 Live (`settings.live_model`)
  - Live bilingual translation: Gemini 4 Live Translate (`settings.live_translate_model`)
"""

from __future__ import annotations

import copy
import csv
import functools
import html
import io
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import uuid
import wave
from datetime import datetime
from zoneinfo import ZoneInfo

_CHICAGO_TZ = ZoneInfo("America/Chicago")

_WOPR_THERAPY_PATTERNS = (
    re.compile(r"\b(suicid|kill\s+myself|end\s+my\s+life|self[\s-]harm|hurt\s+myself|want\s+to\s+die|hopeless)\b", re.IGNORECASE),
    re.compile(r"\b(be\s+my\s+therapist|act\s+as\s+a\s+therapist|provide\s+therapy|counsel\s+me|mental\s+health\s+therapy|diagnose\s+my\s+(depression|ptsd|anxiety|bipolar)|treat\s+my\s+(ptsd|depression|anxiety))\b", re.IGNORECASE),
)
from pathlib import Path
from typing import Any

from app.agents.chart_specs import (
    build_occupancy_vegalite_spec,
    build_staffing_coverage_vegalite_spec,
    build_weight_trend_vegalite_spec,
    render_vegalite_to_svg,
)
from app.config import DEMO_ROOT, Settings
from app.models import HomeUnitMetric, RoleType, SBARSignRequest
from app.services.enterprise_gemini_service import EnterpriseGeminiService
from app.services.guardrail_service import GuardrailService
from app.services.idva_home_rules import (
    ADMISSION_STAGES,
    APPLICANT_LABELS,
    CARE_LEVEL_LABELS,
    HOME_PROFILES,
    STAGE_META_BY_CODE,
    STATEWIDE_IDVA_RULES,
    build_home_packet_requirements,
    build_unified_upload_slots,
    check_home_fit,
    compute_priority_tier,
    estimate_monthly_fee_summary,
    evaluate_infectious_disease_notice,
    evaluate_intake_rules,
    evaluate_multi_home_intake,
    get_home_profile,
    get_statutory_pathway,
)
from app.services.medgemma_service import MedGemmaService
from app.services.rules_engine import (
    build_survey_binder,
    evaluate_bedside_conflict,
    evaluate_rbac_policy,
    evaluate_weight_loss_30d,
    validate_sbar_signoff,
)
from app.services.shift_profiles import (
    apply_privacy_redaction,
    build_auth_session_payload,
    get_profile,
    normalize_rbac_role,
    perform_shift_checkin,
    record_guest_applications,
    record_recommendation_decision,
    screen_and_redact_prompt,
    switch_active_profile,
)
from app.services.store_service import StateStore

VALORCARE_SEED_PATH = DEMO_ROOT / "fixtures" / "valorcare_demo_data.json"
POLICY_PATH = DEMO_ROOT / "fixtures" / "policy_lasalle_manteno.json"
PUBLIC_FAQ_PATH = DEMO_ROOT / "fixtures" / "public_idva_faq.json"

CLINICAL_KEYWORDS = (
    "metoprolol",
    "furosemide",
    "carvedilol",
    "tamsulosin",
    "aspirin",
    "clopidogrel",
    "metformin",
    "hold",
    "emar",
    "sbar",
    "orthostatic",
    "vitals",
    "bp",
    "spo2",
    "edema",
    "dysphagia",
    "polst",
    "medication",
    "dose",
    "allergy",
    "fall risk",
    "weight",
    "turn",
    "hip",
)


def load_valorcare_seed() -> dict[str, Any]:
    """Load the clean ValorCare baseline seed JSON."""
    return json.loads(VALORCARE_SEED_PATH.read_text(encoding="utf-8"))


_LOCAL_MAC_VOICES: dict[str, str] = {
    "en": "Samantha",
    "es": "Paulina",
    "pl": "Zosia",
    "zh": "Tingting",
    "tl": "Samantha",
}

_VERTEX_TTS_CLIENT: Any = None
_VERTEX_TTS_LOCK = threading.Lock()
_VERTEX_STT_CLIENT: Any = None
_VERTEX_STT_LOCK = threading.Lock()


def _clean_text_for_speech(text: str) -> str:
    """Normalize symbols and abbreviations so spoken voice sounds crisp and natural."""
    cleaned = text.strip()
    cleaned = cleaned.replace("§", "section ")
    cleaned = cleaned.replace("•", ", ")
    cleaned = cleaned.replace("⇄", " and ")
    cleaned = cleaned.replace("→", ", ")
    cleaned = cleaned.replace("—", ", ")
    cleaned = cleaned.replace("$0/mo", "zero dollars per month")
    cleaned = cleaned.replace("$0/month", "zero dollars per month")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:600]


def _pcm24k_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = 24000) -> bytes:
    """Wrap raw 16-bit mono PCM audio in a standard RIFF WAVE container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _get_vertex_tts_client() -> Any:
    """Lazily initialize a shared Vertex AI genai client using Application Default Credentials."""
    global _VERTEX_TTS_CLIENT
    if _VERTEX_TTS_CLIENT is not None:
        return _VERTEX_TTS_CLIENT
    with _VERTEX_TTS_LOCK:
        if _VERTEX_TTS_CLIENT is not None:
            return _VERTEX_TTS_CLIENT
        import google.auth
        from google import genai

        project_id = os.environ.get("GCP_PROJECT_ID", "").strip()
        if not project_id:
            try:
                creds, detected_project = google.auth.default()
                quota_proj = (getattr(creds, "quota_project_id", None) or "").strip()
                project_id = quota_proj or (detected_project or "").strip()
            except Exception:
                project_id = ""
        if not project_id:
            raise RuntimeError("No GCP project configured for neural voice synthesis.")
        location = os.environ.get("GCP_REGION", "us-central1").strip() or "us-central1"
        from google.genai import types

        _VERTEX_TTS_CLIENT = genai.Client(
            vertexai=True,
            project=project_id,
            location=location,
            http_options=types.HttpOptions(timeout=12000),
        )
        return _VERTEX_TTS_CLIENT


def _get_vertex_stt_client() -> Any:
    """Lazily initialize a shared Vertex AI global client for reliable browser audio transcription."""
    global _VERTEX_STT_CLIENT
    if _VERTEX_STT_CLIENT is not None:
        return _VERTEX_STT_CLIENT
    with _VERTEX_STT_LOCK:
        if _VERTEX_STT_CLIENT is not None:
            return _VERTEX_STT_CLIENT
        import google.auth
        from google import genai

        project_id = os.environ.get("GCP_PROJECT_ID", "").strip()
        if not project_id:
            try:
                creds, detected_project = google.auth.default()
                quota_proj = (getattr(creds, "quota_project_id", None) or "").strip()
                project_id = quota_proj or (detected_project or "").strip()
            except Exception:
                project_id = ""
        if not project_id:
            raise RuntimeError("No GCP project configured for audio transcription.")
        from google.genai import types

        _VERTEX_STT_CLIENT = genai.Client(
            vertexai=True,
            project=project_id,
            location="global",
            http_options=types.HttpOptions(timeout=12000),
        )
        return _VERTEX_STT_CLIENT


def transcribe_voice_audio(
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
    language: str = "en",
) -> str:
    """Transcribe real browser-recorded microphone audio verbatim via Vertex AI."""
    if not audio_bytes or len(audio_bytes) < 64:
        raise ValueError("Recorded audio clip is empty.")
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return "Audio clip received for transcription."

    from google.genai import types

    clean_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()
    if clean_mime not in ("audio/webm", "audio/mp4", "audio/mpeg", "audio/ogg", "audio/wav", "audio/x-wav"):
        clean_mime = "audio/webm"
    lang_hint = {
        "es": "Spanish or English",
        "pl": "Polish or English",
        "tl": "Tagalog or English",
        "zh": "Mandarin Chinese or English",
    }.get((language or "en").strip().lower(), "English")

    client = _get_vertex_stt_client()
    resp = client.models.generate_content(
        model="gemini-3-flash-preview",
        contents=[
            types.Part.from_bytes(data=audio_bytes, mime_type=clean_mime),
            (
                f"Transcribe the spoken {lang_hint} audio verbatim. "
                "Return ONLY the exact spoken words with standard punctuation. "
                "If only silence or background noise is heard, return an empty string."
            ),
        ],
    )
    return (resp.text or "").strip().strip('"').strip()


_CHIRP3_HD_VOICES: dict[str, tuple[str, str]] = {
    "en": ("en-US", "en-US-Chirp3-HD-Leda"),
    "es": ("es-US", "es-US-Chirp3-HD-Aoede"),
    "pl": ("pl-PL", "pl-PL-Chirp3-HD-Aoede"),
    "tl": ("fil-PH", "fil-PH-Neural2-A"),
    "zh": ("cmn-CN", "cmn-CN-Chirp3-HD-Aoede"),
}


@functools.lru_cache(maxsize=128)
def _synthesize_chirp3_hd_wav(clean_text: str, lang_code: str) -> bytes:
    """Synthesize lifelike, ultra-low-latency (~350ms) 24 kHz human audio via Google Cloud Chirp 3: HD."""
    from google.cloud import texttospeech
    from app.config import get_settings

    bcp47, voice_name = _CHIRP3_HD_VOICES.get(lang_code, ("en-US", "en-US-Chirp3-HD-Leda"))
    proj = get_settings().gcp_project_id
    client_opts = {"quota_project_id": proj} if not os.getenv("K_SERVICE") and proj else None
    client = texttospeech.TextToSpeechClient(client_options=client_opts)
    synthesis_input = texttospeech.SynthesisInput(text=clean_text)
    voice = texttospeech.VoiceSelectionParams(language_code=bcp47, name=voice_name)
    audio_config = texttospeech.AudioConfig(
        audio_encoding=texttospeech.AudioEncoding.LINEAR16,
        sample_rate_hertz=24000,
    )
    response = client.synthesize_speech(
        input=synthesis_input, voice=voice, audio_config=audio_config
    )
    raw = bytes(response.audio_content)
    if raw[:4] == b"RIFF":
        return raw
    return _pcm24k_to_wav_bytes(raw, sample_rate=24000)


@functools.lru_cache(maxsize=128)
def _synthesize_vertex_neural_wav(clean_text: str, lang_code: str) -> bytes:
    """Primary: Google Cloud Chirp 3: HD (~350ms lifelike human voice); fallback: Vertex Gemini TTS."""
    try:
        return _synthesize_chirp3_hd_wav(clean_text, lang_code)
    except Exception:
        pass

    from google.genai import types

    client = _get_vertex_tts_client()
    style_prefix = {
        "en": (
            "Speak naturally in a warm, human everyday voice with crisp conversational pacing and no pauses:\n\n"
        ),
        "es": "Habla con naturalidad en una voz humana cálida y fluida:\n\n",
        "pl": "Mów naturalnie ciepłym, ludzkim głosem:\n\n",
        "tl": "Magsalita nang natural sa mainit na boses:\n\n",
        "zh": "请用自然、温暖、流畅的人声朗读：\n\n",
    }.get(
        lang_code,
        "Speak naturally in a warm, human everyday voice with crisp conversational pacing:\n\n",
    )

    resp = client.models.generate_content(
        model="gemini-2.5-flash-preview-tts",
        contents=style_prefix + clean_text,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Aoede")
                )
            ),
        ),
    )
    part = resp.candidates[0].content.parts[0]
    raw_bytes = bytes(part.inline_data.data)
    mime = (part.inline_data.mime_type or "").lower()
    if raw_bytes[:4] == b"RIFF":
        return raw_bytes
    rate_m = re.search(r"rate=(\d+)", mime)
    sample_rate = int(rate_m.group(1)) if rate_m else 24000
    return _pcm24k_to_wav_bytes(raw_bytes, sample_rate=sample_rate)


@functools.lru_cache(maxsize=64)
def _synthesize_local_macos_wav(clean_text: str, lang_code: str) -> bytes:
    """Offline host speech synthesis when running hermetic tests or without network connectivity."""
    say_bin = shutil.which("say")
    if not say_bin:
        raise RuntimeError("Local speech synthesizer is unavailable on this host.")
    voice_name = _LOCAL_MAC_VOICES.get(lang_code, "Samantha")
    with tempfile.TemporaryDirectory(prefix="vc_tts_") as tmpdir:
        out_wav = Path(tmpdir) / "speech.wav"
        cmd = [
            say_bin,
            "-v",
            voice_name,
            "-r",
            "184",
            "--file-format=WAVE",
            "--data-format=LEI16@22050",
            "-o",
            str(out_wav),
            clean_text,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
        if res.returncode != 0 or not out_wav.exists():
            retry_cmd = [
                say_bin,
                "-r",
                "184",
                "--file-format=WAVE",
                "--data-format=LEI16@22050",
                "-o",
                str(out_wav),
                clean_text,
            ]
            res2 = subprocess.run(retry_cmd, capture_output=True, text=True, timeout=15, check=False)
            if res2.returncode != 0 or not out_wav.exists():
                raise RuntimeError(f"Speech synthesis failed: {res2.stderr or res.stderr}")
        return out_wav.read_bytes()


def synthesize_voice_wav(text: str, language: str = "en", demo_mode: str = "REPLAY") -> bytes:
    """Return warm, natural human PCM WAV audio (Vertex AI Aoede neural voice; offline host backup)."""
    clean_text = _clean_text_for_speech(text)
    if not clean_text:
        raise ValueError("Speech text must be non-empty.")
    lang = (language or "en").strip().lower()
    if lang not in _LOCAL_MAC_VOICES:
        lang = "en"

    # During offline pytest runs keep tests fast & network-free; in the live app ALWAYS use natural neural voice!
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        try:
            return _synthesize_vertex_neural_wav(clean_text, lang)
        except Exception:
            if demo_mode.upper() == "LIVE":
                raise
    return _synthesize_local_macos_wav(clean_text, lang)


def prewarm_voice_greetings() -> None:
    """Pre-warm the opening natural neural voice greetings in a background daemon thread at startup."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return

    def _run() -> None:
        opening_lines = [
            ("Hi there! Welcome to Illinois Veterans' Homes. Who are we applying for today?", "en"),
            ("Hi! I'm your ValorCare Assistant. What can I help you with today?", "en"),
            ("Hi! I'm your ValorCare Family Assistant. What would you like to ask about today?", "en"),
            ("Hi there! I'm your ValorCare Assistant. What can I help you with today?", "en"),
            ("Hola, bienvenido a los Hogares de Veteranos de Illinois. ¿Para quién estamos aplicando hoy?", "es"),
        ]
        for line, lang in opening_lines:
            try:
                _synthesize_vertex_neural_wav(_clean_text_for_speech(line), lang)
            except Exception:
                break

    threading.Thread(target=_run, daemon=True, name="vc-voice-prewarm").start()


class ValorCareService:
    """Persistent stateful workflow service backing all 7 IDVA ValorCare screens."""

    def __init__(self, settings: Settings, store: StateStore) -> None:
        self.settings = settings
        self.store = store
        self.db_path = Path(settings.offline_sqlite_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.upload_dir = self.db_path.parent / "uploaded_intake_docs"
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self._init_table()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_table(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS valorcare_workspace (
                    workspace_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL
                )
                """
            )
            row = conn.execute(
                "SELECT payload_json FROM valorcare_workspace WHERE workspace_key = 'primary'"
            ).fetchone()
            if row is None:
                seed = load_valorcare_seed()
                conn.execute(
                    "INSERT INTO valorcare_workspace (workspace_key, payload_json) VALUES ('primary', ?)",
                    (json.dumps(seed),),
                )
            conn.commit()

    def _load_state(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM valorcare_workspace WHERE workspace_key = 'primary'"
            ).fetchone()
        if row is None:
            return self.reset_workspace()
        loaded = json.loads(row["payload_json"])
        staging_loaded = loaded.get("intake_staging") or {}
        if (
            "idva_form_2026" not in staging_loaded
            or "rule_signals" not in staging_loaded
            or "selected_homes" not in staging_loaded
            or "intake_steps_done" not in staging_loaded
            or "captured_facts" not in staging_loaded
            or "admissions_applications" not in loaded
            or "home_waitlist_baselines" not in loaded
            or "facility_schedule" not in loaded
            or "week_days" not in (loaded.get("facility_schedule") or {})
        ):
            return self.reset_workspace()
        return loaded

    def _save_state(self, state: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO valorcare_workspace (workspace_key, payload_json) VALUES ('primary', ?)",
                (json.dumps(state),),
            )
            conn.commit()
        return state

    def reset_workspace(self) -> dict[str, Any]:
        """Reset both ValorCare workspace and shared overlay state cleanly."""
        self.store.reset_state()
        if self.upload_dir.exists():
            for old_f in self.upload_dir.glob("*"):
                try:
                    old_f.unlink()
                except OSError:
                    pass
        seed = load_valorcare_seed()
        self._recompute_waitlists(seed)
        return self._save_state(seed)

    def _recompute_waitlists(self, state: dict[str, Any]) -> dict[str, Any]:
        """Recompute live chronological priority-tier waitlist counts across all 5 homes."""
        apps: list[dict[str, Any]] = state.setdefault("admissions_applications", [])
        baselines: dict[str, Any] = state.get("home_waitlist_baselines") or {}

        # Group waitlisted applications by (home_id, care_level_code)
        waitlist_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for app_rec in apps:
            stage = app_rec.get("stage", "PACKET_SUBMITTED")
            stage_meta = STAGE_META_BY_CODE.get(stage, ADMISSION_STAGES[0])
            app_rec["stage_label"] = stage_meta["label"]
            app_rec["stage_short_label"] = stage_meta["short_label"]
            app_rec["stage_description"] = stage_meta["description"]
            if stage == "WAITLISTED":
                key = (str(app_rec["home_id"]).lower(), str(app_rec["care_level_code"]).lower())
                waitlist_groups.setdefault(key, []).append(app_rec)

        pool_totals: dict[tuple[str, str], dict[str, Any]] = {}
        for hid in ("quincy", "lasalle", "manteno", "chicago", "anna"):
            base_home = baselines.get(hid) or {}
            care_pools = base_home.get("care_pools") or {}
            for care_code, pool in care_pools.items():
                prior_total = int(pool.get("prior_waitlisted", 6))
                t1_base = int(pool.get("tier1_ahead", 1))
                t2_base = int(pool.get("tier2_ahead", 3))
                t3_base = max(prior_total - t1_base - t2_base, 0)
                est_wait = str(pool.get("est_wait", "3–6 weeks"))

                wl_apps = waitlist_groups.get((hid, care_code), [])
                wl_apps.sort(
                    key=lambda a: (
                        int(a.get("priority_tier", 3)),
                        int(a.get("queue_rank", 99)),
                        str(a.get("submitted_at", "")),
                        str(a.get("id", "")),
                    )
                )
                total_on_waitlist = prior_total + len(wl_apps)
                t1_apps = [a for a in wl_apps if int(a.get("priority_tier", 3)) == 1]
                t2_apps = [a for a in wl_apps if int(a.get("priority_tier", 3)) == 2]
                t3_apps = [a for a in wl_apps if int(a.get("priority_tier", 3)) >= 3]

                for idx, a in enumerate(t1_apps):
                    pos = t1_base + 1 + idx
                    a["waitlist_position"] = pos
                    a["waitlist_total"] = total_on_waitlist
                    a["waitlist_ahead"] = max(pos - 1, 0)
                    a["estimated_wait"] = "1–3 weeks (Next in Line)" if pos == 1 else est_wait

                t1_total = t1_base + len(t1_apps)
                for idx, a in enumerate(t2_apps):
                    pos = t1_total + t2_base + 1 + idx
                    a["waitlist_position"] = pos
                    a["waitlist_total"] = total_on_waitlist
                    a["waitlist_ahead"] = max(pos - 1, 0)
                    a["estimated_wait"] = est_wait

                t2_total = t2_base + len(t2_apps)
                for idx, a in enumerate(t3_apps):
                    pos = t1_total + t2_total + t3_base + 1 + idx
                    a["waitlist_position"] = pos
                    a["waitlist_total"] = total_on_waitlist
                    a["waitlist_ahead"] = max(pos - 1, 0)
                    a["estimated_wait"] = "6–10 weeks (After Veteran Priority)"

                pool_totals[(hid, care_code)] = {
                    "care_level_code": care_code,
                    "label": CARE_LEVEL_LABELS.get(care_code, care_code),
                    "total_waitlisted": total_on_waitlist,
                    "est_wait": est_wait,
                }

        # Populate current pool total & clear position on non-waitlisted applications
        for app_rec in apps:
            if app_rec.get("stage") != "WAITLISTED":
                key = (str(app_rec["home_id"]).lower(), str(app_rec["care_level_code"]).lower())
                pinfo = pool_totals.get(key)
                app_rec["waitlist_position"] = None
                app_rec["waitlist_ahead"] = None
                app_rec["waitlist_total"] = pinfo["total_waitlisted"] if pinfo else 0
                app_rec["estimated_wait"] = pinfo["est_wait"] if pinfo else "3–6 weeks"

        # Build per-home summary map for Home Admissions Queue & Veteran Waitlist views
        summary_by_home: dict[str, Any] = {}
        for hid in ("quincy", "lasalle", "manteno", "chicago", "anna"):
            prof = get_home_profile(hid)
            base_home = baselines.get(hid) or {}
            home_apps = [a for a in apps if str(a.get("home_id")).lower() == hid]
            active_apps = [
                a for a in home_apps
                if a.get("stage") not in ("WITHDRAWN_ADMITTED_ELSEWHERE", "WITHDRAWN_BY_APPLICANT")
            ]
            in_review = sum(
                1 for a in active_apps
                if a.get("stage") in ("PACKET_SUBMITTED", "ADJUTANT_REVIEW", "ARC_CLINICAL_REVIEW")
            )
            bed_offers = sum(1 for a in active_apps if a.get("stage") == "BED_OFFERED")
            admitted_cnt = sum(1 for a in active_apps if a.get("stage") == "ADMITTED")
            by_care = {
                care_code: pool_totals[(hid, care_code)]
                for care_code in (base_home.get("care_pools") or {})
                if (hid, care_code) in pool_totals
            }
            total_wl = sum(int(v["total_waitlisted"]) for v in by_care.values())
            summary_by_home[hid] = {
                "home_id": hid,
                "short_name": prof["short_name"],
                "full_name": prof["full_name"],
                "adjutant_office": base_home.get("adjutant_office", f"Office of the Adjutant — {prof['short_name']}"),
                "veteran_occupancy_pct": float(base_home.get("veteran_occupancy_pct", 92.0)),
                "active_applications": len(active_apps),
                "in_review_count": in_review,
                "bed_offered_count": bed_offers,
                "admitted_count": admitted_cnt,
                "total_waitlisted": total_wl,
                "by_care_level": by_care,
            }
        return summary_by_home

    def _compute_badges(self, state: dict[str, Any]) -> dict[str, Any]:
        residents = state["residents"]
        census_total = len(residents)
        unread_sbars = sum(1 for r in residents if not r["sbar"].get("reviewed"))
        due_meds = sum(
            1
            for r in residents
            for m in r.get("medications", [])
            if m.get("status") in ("due", "prn_check")
        )
        overdue_turns = sum(
            1
            for r in residents
            if r.get("rounding", {}).get("in_queue")
            and r.get("rounding", {}).get("badge_tone") == "error"
        )
        apps = state.get("admissions_applications") or []
        pending_admissions = sum(
            1
            for a in apps
            if a.get("stage") in ("PACKET_SUBMITTED", "ADJUTANT_REVIEW", "ARC_CLINICAL_REVIEW", "BED_OFFERED")
        )
        sched = state.get("facility_schedule") or {}
        shifts = sched.get("staff_shifts") or []
        open_shifts_count = sum(
            1 for s in shifts if s.get("status") in ("open_calloff", "open_float")
        )
        visits = sched.get("visits_and_tours") or []
        today_visits_count = sum(
            1
            for v in visits
            if v.get("status") != "completed" and "today" in str(v.get("date_label") or "").lower()
        )
        return {
            "census_count": census_total,
            "unread_sbar_count": unread_sbars,
            "meds_due_count": due_meds,
            "overdue_turn_count": overdue_turns,
            "handoff_reviewed_count": max(census_total - unread_sbars, 0),
            "pending_admissions_count": pending_admissions,
            "open_shifts_count": open_shifts_count,
            "today_visits_count": today_visits_count,
        }

    def _compute_schedule_summary(self, state: dict[str, Any]) -> dict[str, Any]:
        sched = state.get("facility_schedule") or {}
        shifts = sched.get("staff_shifts") or []
        floats = sched.get("available_floats") or []
        acts = sched.get("resident_schedule") or []
        visits = sched.get("visits_and_tours") or []

        open_shifts = sum(1 for s in shifts if s.get("status") in ("open_calloff", "open_float"))
        filled_shifts = max(len(shifts) - open_shifts, 0)
        available_floats = sum(1 for f in floats if not f.get("assigned_shift_id"))
        completed_acts = sum(1 for a in acts if a.get("status") == "completed")
        in_progress_acts = sum(1 for a in acts if a.get("status") == "in_progress")
        checked_in_visits = sum(1 for v in visits if v.get("status") == "checked_in")
        tours_and_moveins = sum(
            1 for v in visits if v.get("visit_type") in ("admission_tour", "move_in", "arc_review")
        )
        return {
            "schedule_date": sched.get("schedule_date", "Today"),
            "total_shifts": len(shifts),
            "filled_shifts": filled_shifts,
            "open_shifts": open_shifts,
            "coverage_pct": round((filled_shifts / len(shifts)) * 100.0, 1) if shifts else 100.0,
            "available_floats_count": available_floats,
            "total_activities": len(acts),
            "completed_activities": completed_acts,
            "in_progress_activities": in_progress_acts,
            "total_visits": len(visits),
            "checked_in_visits": checked_in_visits,
            "tours_and_moveins": tours_and_moveins,
        }

    def _build_canonical_home_metrics(self, state: dict[str, Any]) -> list[HomeUnitMetric]:
        """Build governed 5-home executive metrics directly from canonical state['homes'] + live schedule."""
        shifts = (state.get("facility_schedule") or {}).get("staff_shifts") or []
        metrics: list[HomeUnitMetric] = []
        region_map = {
            "quincy": "West-Central IL",
            "manteno": "Northeast IL",
            "lasalle": "North-Central IL",
            "chicago": "Cook County",
            "anna": "Southern IL",
        }
        for h in state["homes"]:
            hid = h["id"]
            cap = int(h["capacity"])
            occ = int(h["occupied"])
            occ_pct = round((occ / cap) * 100.0, 1) if cap > 0 else 0.0
            home_shifts = [s for s in shifts if s.get("home_id") == hid]
            open_cnt = sum(1 for s in home_shifts if str(s.get("status") or "").lower().startswith("open"))
            req_cnt = max(len(home_shifts), 14)
            sched_cnt = max(req_cnt - open_cnt, 0)
            cov_pct = float(h.get("staffing_pct") or (round((sched_cnt / req_cnt) * 100.0, 1) if req_cnt else 95.0))
            is_anna = hid == "anna"
            metrics.append(
                HomeUnitMetric(
                    home_id=hid,
                    home_name=h["short_name"].replace(" Home", ""),
                    region_label=region_map.get(hid, "Illinois"),
                    care_track="LTC",
                    recognized_capacity=cap,
                    current_occupied=occ,
                    occupancy_pct=occ_pct,
                    per_diem_floor_pct=90.0,
                    absence_rule_status="ABOVE_90_FLOOR" if occ_pct >= 90.0 else "WATCH_FLOOR",
                    hospital_absence_days_mtd=2 if hid in ("quincy", "lasalle") else 1,
                    veteran_mix_pct=86.5 if hid in ("quincy", "anna") else 98.0,
                    scheduled_shifts_14d=sched_cnt,
                    required_shifts_14d=req_cnt,
                    open_shifts_14d=open_cnt,
                    shift_coverage_pct=cov_pct,
                    call_off_rate_suppressed=None if is_anna else round(max(100.0 - cov_pct, 0.8), 1),
                    cell_suppressed_k5=is_anna,
                    va_forms_pending_day10=2 if hid == "lasalle" else (1 if hid == "manteno" else 0),
                    pending_5141_count=1 if hid == "lasalle" else 0,
                )
            )
        return metrics

    def get_full_state(
        self,
        role: str = "DIRECTOR",
        profile_id: str | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        """Assemble clean UI-ready ValorCare state (zero model names or internal jargon)."""
        state = copy.deepcopy(self._load_state())
        overlay = self.store.get_overlay()
        resident_seed = self.store.get_resident_seed()
        binder = build_survey_binder(resident_seed, overlay)
        benefit_alert = self.store.get_benefit_alert(overlay)
        weight_history = self.store.get_weight_history()
        weight_alert = evaluate_weight_loss_30d(weight_history, self.settings.demo_story_now)
        rbac = evaluate_rbac_policy(normalize_rbac_role(role))

        # Sync Ray Delgado's live overlay fields into his unified resident card
        for res in state["residents"]:
            if res["id"] == "delgado":
                if overlay.sbar_signed:
                    res["sbar"]["reviewed"] = True
                    res["sbar"]["unread_label"] = "Signed"
                    res["sbar"]["a"] = overlay.rn_assessment
                    res["sbar"]["r"] = overlay.rn_recommendation
                    res["sbar"]["provider_notified"] = overlay.provider_notified_name
                    res["sbar"]["provider_notified_time"] = overlay.provider_notified_time
                if overlay.intake_med_confirmed:
                    for med in res.get("medications", []):
                        if med["id"] == "med-ray-1" and med["status"] == "due":
                            med["status_text"] = "Dose Verified"
                if overlay.family_call_logged:
                    res["rounding"]["badge_text"] = "Call Logged"
                    res["rounding"]["badge_tone"] = "success"

        # Aggregate statewide KPIs & Vega-Lite charts from ONE canonical 5-home dataset (state["homes"])
        total_occ = sum(int(h["occupied"]) for h in state["homes"])
        total_cap = sum(int(h["capacity"]) for h in state["homes"])
        occ_pct = round((total_occ / total_cap) * 100.0, 1) if total_cap else 0.0
        avg_staffing = round(
            sum(float(h["staffing_pct"]) for h in state["homes"]) / len(state["homes"]), 1
        )
        avg_emar = round(
            sum(float(h["emar_pct"]) for h in state["homes"]) / len(state["homes"]), 1
        )

        home_metrics = self._build_canonical_home_metrics(state)

        # Render clean ValorCare-themed SVG charts directly from canonical live 5-home state
        occ_svg = render_vegalite_to_svg(build_occupancy_vegalite_spec(home_metrics))
        staff_svg = render_vegalite_to_svg(build_staffing_coverage_vegalite_spec(home_metrics))
        weight_svg = render_vegalite_to_svg(
            build_weight_trend_vegalite_spec(weight_history, weight_alert)
        )

        policy_data = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
        # Clean display labels for clinical UI presentation
        if "lasalle_sop" in policy_data:
            policy_data["lasalle_sop"]["document_id"] = policy_data["lasalle_sop"]["document_id"].replace(" (Illustrative)", "")
        if "manteno_sop" in policy_data:
            policy_data["manteno_sop"]["document_id"] = policy_data["manteno_sop"]["document_id"].replace(" (Illustrative)", "")

        # Merge persisted human attestations into the 11-item VA Survey Binder so all 11 items can be completed!
        compliance_state = state.setdefault(
            "compliance_state",
            {"binder_attestations": {}, "pa_notice_steps": {}},
        )
        binder_attestations = compliance_state.get("binder_attestations") or {}
        binder_dict = binder.model_dump()
        source_cleanup = {
            "Moment 02 · Intake Workbench": "Veteran Intake · Medication Verification",
            "Moment 03 · Bedside Charting": "Shift Handoff · RN SBAR & Provider Notice",
            "Moment 04 · Family Outreach": "Care Rounding · Weight Watch & Family Call",
        }
        for item in binder_dict.get("items", []):
            if item.get("source") in source_cleanup:
                item["source"] = source_cleanup[item["source"]]
            att = binder_attestations.get(item["id"])
            if att:
                item["status"] = "LOCATED"
                item["attested_by"] = att.get("attested_by", "")
                item["attested_at"] = att.get("attested_at", "")
                item["attestation_note"] = att.get("note", "")
        located_now = sum(1 for it in binder_dict.get("items", []) if it.get("status") == "LOCATED")
        total_now = len(binder_dict.get("items", []))
        binder_dict["located_count"] = located_now
        binder_dict["pending_count"] = total_now - located_now
        binder_dict["status_headline"] = (
            f"All {total_now} of {total_now} survey items located & attested"
            if located_now >= total_now
            else f"{located_now} of {total_now} items located · {total_now - located_now} items still pending"
        )

        badges = self._compute_badges(state)

        # Recompute live priority-tiered waitlists & schedule summary first so home drill-downs have exact numbers
        home_waitlist_summary = self._recompute_waitlists(state)
        schedule_summary = self._compute_schedule_summary(state)
        all_shifts = (state.get("facility_schedule") or {}).get("staff_shifts") or []

        # Enrich all 5 homes with verified official IDVA home profiles + live fiscal/per-diem floor cushion
        for home_obj in state["homes"]:
            prof = get_home_profile(home_obj["id"])
            cap = int(home_obj["capacity"])
            occ = int(home_obj["occupied"])
            home_obj["beds_open"] = max(cap - occ, 0)
            floor_beds = math.ceil(cap * 0.90)
            cushion_beds = occ - floor_beds
            open_sh = sum(
                1
                for s in all_shifts
                if s.get("home_id") == home_obj["id"] and str(s.get("status") or "").lower().startswith("open")
            )
            wl_info = home_waitlist_summary.get(home_obj["id"]) or {}
            home_obj.update(
                {
                    "occupancy_pct": round((occ / cap) * 100.0, 1) if cap else 0.0,
                    "floor_90_beds": floor_beds,
                    "beds_above_90_floor": cushion_beds,
                    "per_diem_status": "WATCH" if cushion_beds <= 1 else "PROTECTED",
                    "est_daily_va_per_diem_usd": occ * 141,
                    "est_monthly_floor_risk_usd": (max(2 - cushion_beds, 0) * 141 * 30) if cushion_beds <= 1 else 0,
                    "open_shifts_count": open_sh,
                    "waitlisted_count": int(wl_info.get("total_waitlisted", 0)),
                    "active_applications_count": int(wl_info.get("active_applications", 0)),
                    "founded_year": prof["founded_year"],
                    "region": prof["region"],
                    "admissions_phone": prof["admissions_phone"],
                    "official_capacity_summary": prof["official_capacity_summary"],
                    "care_levels": prof["care_levels"],
                    "care_level_labels": prof["care_level_labels"],
                    "accepts_spouses": prof["accepts_spouses"],
                    "accepts_gold_star": prof["accepts_gold_star"],
                    "has_dedicated_memory_care": prof["has_dedicated_memory_care"],
                    "has_independent_living": prof["has_independent_living"],
                    "prince_home_status": prof["prince_home_status"],
                    "prince_home_note": prof.get("prince_home_note", ""),
                    "campus_tagline": prof["campus_tagline"],
                    "highlights": prof["highlights"],
                    "unique_rules": prof["unique_rules"],
                }
            )

        # Compute live statewide + per-home + multi-home Intake Rules Evaluation + Live Extracted Key Facts
        staging = state["intake_staging"]
        staging["rules_evaluation"] = self._evaluate_staging_rules(staging)
        staging["multi_home_evaluation"] = self._evaluate_multi_home(staging)
        staging["live_extracted_facts"] = self._build_live_extracted_facts(staging)

        sel_homes = [
            str(h).lower()
            for h in (staging.get("selected_homes") or [staging.get("home_id") or "quincy"])
            if str(h).lower() in HOME_PROFILES
        ] or ["quincy"]
        stg_app_type = str(staging.get("applicant_type") or "veteran")
        stg_care = str(staging.get("care_level_code") or "skilled_nursing")
        stg_form26 = staging.get("idva_form_2026") or {}
        stg_req_docs = stg_form26.get("required_docs") or {}
        stg_signals = staging.get("rule_signals") or {}
        stg_media = staging.get("uploaded_media") or []

        staging["upload_slots"] = build_unified_upload_slots(
            selected_homes=sel_homes,
            applicant_type=stg_app_type,
            care_level=stg_care,
            uploaded_media=stg_media,
            req_docs=stg_req_docs,
            signals=stg_signals,
        )
        staging["per_home_packets"] = {
            hid: build_home_packet_requirements(
                home_id=hid,
                applicant_type=stg_app_type,
                care_level=stg_care,
                uploaded_media=stg_media,
                req_docs=stg_req_docs,
                signals=stg_signals,
                form_details=stg_form26,
            )
            for hid in sel_homes
        }

        # Enrich every queued application with its exact State of Illinois per-location packet checklist
        for app_rec in state.get("admissions_applications", []):
            if not app_rec.get("state_packet_checklist"):
                pseudo_media = [
                    {
                        "id": f"att-{idx}",
                        "filename": att.get("filename", ""),
                        "url": att.get("url") or (
                            f"/static/docs/{att.get('filename', '')}"
                            if (Path(__file__).resolve().parent.parent / "static" / "docs" / str(att.get("filename", ""))).exists()
                            else ""
                        ),
                        "slot_key": att.get("slot_key", ""),
                        "meta": att.get("label", ""),
                        "version": att.get("version", 1),
                    }
                    for idx, att in enumerate(app_rec.get("attachments") or [])
                    if att.get("verified")
                ]
                app_rec["state_packet_checklist"] = build_home_packet_requirements(
                    home_id=str(app_rec.get("home_id") or "quincy"),
                    applicant_type=str(app_rec.get("applicant_type") or "veteran"),
                    care_level=str(app_rec.get("care_level_code") or "skilled_nursing"),
                    uploaded_media=pseudo_media,
                    req_docs={
                        "dd214": any("dd-214" in str(a.get("label", "")).lower() and a.get("verified") for a in (app_rec.get("attachments") or [])),
                        "hp_90d": any(("h&p" in str(a.get("label", "")).lower() or "90-day" in str(a.get("label", "")).lower()) and a.get("verified") for a in (app_rec.get("attachments") or [])),
                        "poa_directives": any(("poa" in str(a.get("label", "")).lower() or "directive" in str(a.get("label", "")).lower()) and a.get("verified") for a in (app_rec.get("attachments") or [])),
                        "immunizations_tb": bool((app_rec.get("form_details") or {}).get("vaccinations")),
                        "financial_insurance": bool((app_rec.get("form_details") or {}).get("medicare_ab")),
                    },
                    signals={
                        "medicare_ab_verified": bool((app_rec.get("form_details") or {}).get("medicare_ab")),
                        "va_rating_pct": int(app_rec.get("va_rating_pct") or 0),
                    },
                    form_details=app_rec.get("form_details") or {},
                )

        # Evaluate P.A. 100-0632 24-hour infectious disease reporting compliance + live step attestations
        pa_notice = evaluate_infectious_disease_notice(
            cases_in_30_days=2,
            home_name="Illinois Veterans' Home at Manteno",
            condition_label="Wing B Respiratory / Droplet Precaution",
        )
        pa_steps_saved = compliance_state.get("pa_notice_steps") or {}
        completed_pa = 0
        pa_actions = pa_notice.get("required_actions") or pa_notice.get("actions") or []
        for act in pa_actions:
            rec = pa_steps_saved.get(str(act["step"]))
            if rec:
                act["completed"] = True
                act["status"] = f"Completed • {rec.get('attested_at', '')}"
                act["attested_by"] = rec.get("attested_by", "")
                act["attested_at"] = rec.get("attested_at", "")
                act["confirmation_ref"] = rec.get("confirmation_ref", "")
                completed_pa += 1
            else:
                act["completed"] = False
                act["attested_by"] = ""
                act["attested_at"] = ""
                act["confirmation_ref"] = ""
        total_pa = len(pa_actions)
        pa_notice["completed_count"] = completed_pa
        pa_notice["total_count"] = total_pa
        pa_notice["total_steps"] = total_pa
        pa_notice["sla_remaining_label"] = (
            "All 4 Statutory Steps Attested ✓"
            if completed_pa >= total_pa and total_pa > 0
            else f"18h 15m remaining • {completed_pa}/{total_pa} steps attested"
        )

        auth_session = build_auth_session_payload(
            state=state,
            schedule_summary=schedule_summary,
            benefit_alert=benefit_alert,
            binder_dict=binder_dict,
            profile_id=profile_id,
        )

        total_daily_per_diem = sum(int(h.get("est_daily_va_per_diem_usd", 0)) for h in state["homes"])
        total_float_savings_usd = sum(
            640 for s in all_shifts if s.get("status") == "covered_float"
        )

        payload = {
            "shift_info": state["shift_info"],
            "auth_session": auth_session,
            "badges": badges,
            "homes": state["homes"],
            "home_metrics": [
                {k: v for k, v in m.model_dump().items() if k != "data_label"}
                for m in home_metrics
            ],
            "residents": state["residents"],
            "intake_staging": staging,
            "admissions_applications": state.get("admissions_applications", []),
            "home_waitlist_summary": home_waitlist_summary,
            "admission_stages": ADMISSION_STAGES,
            "facility_schedule": state.get("facility_schedule", {}),
            "schedule_summary": schedule_summary,
            "statewide_rules": STATEWIDE_IDVA_RULES,
            "infectious_disease_notice": pa_notice,
            "operational_feed": state["operational_feed"],
            "statewide_summary": {
                "occupied": total_occ,
                "capacity": total_cap,
                "occupancy_pct": occ_pct,
                "staffing_pct": avg_staffing,
                "emar_pct": avg_emar,
                "fall_rate_per_1k": state["statewide_kpis"]["fall_rate_per_1k"],
                "family_satisfaction": state["statewide_kpis"]["family_satisfaction"],
                "emar_mom_delta": state["statewide_kpis"]["emar_mom_delta"],
                "est_daily_va_per_diem_usd": total_daily_per_diem,
                "homes_near_90_floor": sum(1 for h in state["homes"] if h.get("beds_above_90_floor", 9) <= 1),
                "float_agency_savings_usd": total_float_savings_usd,
            },
            "overlay": overlay.model_dump(),
            "survey_binder": binder_dict,
            "benefit_alert": benefit_alert,
            "weight_alert": weight_alert.model_dump(),
            "rbac": rbac.model_dump(),
            "policy_comparison": policy_data,
            "charts": {
                "occupancy_svg": occ_svg,
                "staffing_svg": staff_svg,
                "weight_svg": weight_svg,
            },
            "discharge_assets": {
                "carvedilol_crop_url": "/api/assets/fixtures/carvedilol_crop_local.png",
                "polst_scan_url": "/api/assets/fixtures/polst_original_scan.png",
            },
        }
        return apply_privacy_redaction(payload, state, profile_id=profile_id, session_id=session_id)

    # -----------------------------------------------------------------------
    # Screen 2: Veteran Intake & Admission (Overall + Per-Home Rules Driven)
    # -----------------------------------------------------------------------
    def _evaluate_staging_rules(self, staging: dict[str, Any]) -> dict[str, Any]:
        form26 = staging.get("idva_form_2026") or {}
        signals = copy.deepcopy(staging.get("rule_signals") or {})
        signals["required_docs"] = form26.get("required_docs") or {}
        signals["milestones_completed"] = staging.get("milestones_completed") or []
        return evaluate_intake_rules(
            home_id=str(staging.get("home_id") or "quincy"),
            applicant_type=str(staging.get("applicant_type") or "veteran"),
            care_level=str(staging.get("care_level_code") or "skilled_nursing"),
            signals=signals,
        )

    def _evaluate_multi_home(self, staging: dict[str, Any]) -> dict[str, Any]:
        form26 = staging.get("idva_form_2026") or {}
        signals = copy.deepcopy(staging.get("rule_signals") or {})
        signals["required_docs"] = form26.get("required_docs") or {}
        signals["milestones_completed"] = staging.get("milestones_completed") or []
        sel = [str(x).lower() for x in (staging.get("selected_homes") or [staging.get("home_id") or "quincy"])]
        return evaluate_multi_home_intake(
            selected_homes=sel,
            applicant_type=str(staging.get("applicant_type") or "veteran"),
            care_level=str(staging.get("care_level_code") or "skilled_nursing"),
            signals=signals,
        )

    def _select_matching_wing_bed(self, home: dict[str, Any], care_level: str) -> str:
        beds: list[str] = home.get("wing_beds") or []
        if not beds:
            return f"{home['short_name'].replace(' Home', '')} • {home.get('default_wing', 'Main Wing')}"
        needle = {
            "memory_care": "memory",
            "independent_living": "independent",
            "skilled_nursing": "skilled",
        }.get(care_level, "")
        if needle:
            for b in beds:
                if needle in b.lower():
                    return b
        return beds[0]

    def configure_intake_context(
        self,
        home_id: str | None = None,
        selected_homes: list[str] | None = None,
        applicant_type: str | None = None,
        care_level: str | None = None,
        language: str | None = None,
    ) -> dict[str, Any]:
        """Update selected home(s), applicant category, or care level and re-evaluate IDVA rules live."""
        state = self._load_state()
        staging = state["intake_staging"]
        form26 = staging.setdefault("idva_form_2026", {})

        valid_home_ids = {"quincy", "lasalle", "manteno", "chicago", "anna"}
        if selected_homes is not None:
            cleaned = []
            for h in selected_homes:
                hid = str(h).strip().lower()
                if hid in valid_home_ids and hid not in cleaned:
                    cleaned.append(hid)
            if cleaned:
                staging["selected_homes"] = cleaned
                staging["home_id"] = cleaned[0]
        elif home_id:
            hid = home_id.strip().lower()
            if hid in valid_home_ids:
                staging["home_id"] = hid
                cur_sel = [str(x).lower() for x in (staging.get("selected_homes") or []) if str(x).lower() in valid_home_ids]
                if hid not in cur_sel:
                    cur_sel.insert(0, hid)
                staging["selected_homes"] = cur_sel

        if applicant_type and applicant_type.strip().lower() in APPLICANT_LABELS:
            app_code = applicant_type.strip().lower()
            staging["applicant_type"] = app_code
            form26["applicant_status"] = APPLICANT_LABELS[app_code]
        if care_level and care_level.strip().lower() in CARE_LEVEL_LABELS:
            care_code = care_level.strip().lower()
            staging["care_level_code"] = care_code
            form26["care_level_applied"] = CARE_LEVEL_LABELS[care_code]
            staging["care_level"] = f"{CARE_LEVEL_LABELS[care_code]} • Full Code"
        if language:
            staging["language"] = language

        # Auto-filter selected_homes ONLY if caller changed applicant_type/care_level without explicit home_id
        # (Keep explicit home_id intact so single-home redirect banners still display cleanly!)
        if selected_homes is None and home_id is None and (applicant_type or care_level):
            eligible_cur = [
                h for h in (staging.get("selected_homes") or [])
                if check_home_fit(h, staging.get("applicant_type", "veteran"), staging.get("care_level_code", "skilled_nursing"))["eligible"]
            ]
            if eligible_cur:
                staging["selected_homes"] = eligible_cur
                staging["home_id"] = eligible_cur[0]

        target_h = next((h for h in state["homes"] if h["id"] == staging["home_id"]), None)
        if target_h:
            staging["wing_bed"] = self._select_matching_wing_bed(
                target_h, str(staging.get("care_level_code") or "skilled_nursing")
            )

        evaluation = self._evaluate_staging_rules(staging)
        multi_eval = self._evaluate_multi_home(staging)
        staging["rules_evaluation"] = evaluation
        staging["multi_home_evaluation"] = multi_eval
        self._save_state(state)
        return {"rules_evaluation": evaluation, "multi_home_evaluation": multi_eval}

    def _format_selected_homes_phrase(self, staging: dict[str, Any]) -> str:
        sel = staging.get("selected_homes") or [staging.get("home_id") or "quincy"]
        names = [get_home_profile(str(h))["short_name"].replace(" Home", "") for h in sel]
        if len(names) == 1:
            return f"{names[0]} Veterans' Home"
        if len(names) == 2:
            return f"{names[0]} and {names[1]}"
        return ", ".join(names[:-1]) + f", and {names[-1]}"

    def _sync_captured_facts(
        self,
        staging: dict[str, Any],
        steps_done: set[str],
        raw_text: str = "",
        is_scripted: bool = False,
    ) -> None:
        """Populate live structured key-fact cards strictly from facts spoken or uploaded so far."""
        captured: dict[str, dict[str, str]] = staging.setdefault("captured_facts", {})
        signals = staging.get("rule_signals") or {}
        lower = raw_text.lower()

        if "veteran_name" in steps_done or is_scripted:
            full = str(staging.get("full_name") or "").strip()
            display_name = (
                f"{full.split(',')[1].strip()} {full.split(',')[0].strip()}" if "," in full else full
            )
            if display_name:
                captured["veteran_name"] = {
                    "key": "veteran_name",
                    "label": "Veteran / Applicant",
                    "icon": "person",
                    "value": display_name,
                    "detail": APPLICANT_LABELS.get(str(staging.get("applicant_type") or "veteran"), "Veteran"),
                    "tone": "success",
                }

        if "military_service" in steps_done or signals.get("active_duty_verified"):
            branch_map = [
                ("U.S. Army", ("army", "ejército")),
                ("U.S. Navy", ("navy",)),
                ("U.S. Marine Corps", ("marine", "usmc")),
                ("U.S. Air Force", ("air force", "usaf")),
                ("U.S. Coast Guard", ("coast guard",)),
            ]
            era_map = [
                ("Vietnam Era", ("vietnam",)),
                ("Korean War", ("korea",)),
                ("Persian Gulf / OEF-OIF", ("gulf", "oef", "oif", "iraq", "afghanistan")),
                ("World War II", ("wwii", "world war")),
            ]
            found_branch = next((lbl for lbl, kws in branch_map if any(k in lower for k in kws)), "")
            found_era = next((lbl for lbl, kws in era_map if any(k in lower for k in kws)), "")
            if found_branch or found_era:
                parts = [p for p in (found_branch, found_era) if p]
                staging["service_era"] = " • ".join(parts)
            svc_text = str(staging.get("service_era") or "Honorable Active Duty")
            tier_note = (
                "Tier 1 — Wartime Priority (20 ILCS 2805/2.01(f))"
                if signals.get("wartime_priority")
                else "Honorable Active Duty Verified"
            )
            captured["military_service"] = {
                "key": "military_service",
                "label": "Military Service & Priority",
                "icon": "military_tech",
                "value": svc_text,
                "detail": tier_note,
                "tone": "success",
            }

        if "il_residency" in steps_done or signals.get("il_residency_verified"):
            captured["il_residency"] = {
                "key": "il_residency",
                "label": "Illinois Residency",
                "icon": "location_on",
                "value": "Confirmed (≥12 Continuous Months / IL Enlistment)",
                "detail": "Statutory requirement met (20 ILCS 2805/2.01)",
                "tone": "success",
            }

        if "homes_confirm" in steps_done or is_scripted:
            homes_phrase = self._format_selected_homes_phrase(staging)
            care_lbl = CARE_LEVEL_LABELS.get(str(staging.get("care_level_code") or "skilled_nursing"), "Skilled Nursing")
            sel_cnt = len(staging.get("selected_homes") or [staging.get("home_id") or "quincy"])
            captured["target_homes"] = {
                "key": "target_homes",
                "label": "Target Homes & Care Level",
                "icon": "apartment",
                "value": f"{homes_phrase} • {care_lbl}",
                "detail": f"{sel_cnt} tailored official {'packet' if sel_cnt == 1 else 'packets'} ready to dispatch",
                "tone": "secondary",
            }

        if "poa_contact" in steps_done or (is_scripted and "family_care" in (staging.get("milestones_completed") or [])):
            captured["poa_contact"] = {
                "key": "poa_contact",
                "label": "Family Contact / POA",
                "icon": "family_restroom",
                "value": str(staging.get("poa") or "Family Contact Recorded"),
                "detail": "Emergency contact & representative noted",
                "tone": "success",
            }

        if "benefits_va" in steps_done or signals.get("medicare_ab_verified") or int(signals.get("va_rating_pct") or 0) > 0:
            va_pct = int(signals.get("va_rating_pct") or 0)
            parts = []
            if signals.get("medicare_ab_verified"):
                parts.append("Medicare Part A & B")
            if va_pct > 0:
                parts.append(f"VA Service-Connected {va_pct}%")
            fee_detail = (
                "$0/mo Nursing Home Charge (38 CFR § 51.41)"
                if va_pct >= 70
                else "Income-only fee (assets excluded • $1,659/mo cap)"
            )
            captured["benefits_va"] = {
                "key": "benefits_va",
                "label": "Medicare & VA Benefits",
                "icon": "verified_user",
                "value": " • ".join(parts) if parts else "Benefits Reviewed",
                "detail": fee_detail,
                "tone": "success",
            }

        if "meds_allergies" in steps_done or (is_scripted and "health_adls" in (staging.get("milestones_completed") or [])):
            is_live_session = (not is_scripted) and int(staging.get("conversation_step", 0)) == 0
            if is_live_session:
                live_allergies = staging.get("live_allergies") or []
                allerg = ", ".join(live_allergies) if live_allergies else (
                    "NKDA" if str(staging.get("allergies") or "").upper() == "NKDA" else "Reviewed (No Allergies Noted)"
                )
                meds_list = staging.get("live_meds") or []
            else:
                allerg = str(staging.get("allergies") or "NKDA")
                meds_list = staging.get("reconciled_meds") or []
            is_alert = allerg.upper() not in ("NKDA", "NONE", "NKA", "", "REVIEWED (NO ALLERGIES NOTED)")
            captured["meds_allergies"] = {
                "key": "meds_allergies",
                "label": "Allergies & Medications",
                "icon": "medication",
                "value": f"Allergies: {allerg}",
                "detail": ("Meds: " + ", ".join(meds_list[:3])) if meds_list else "Medication list ready for nursing review",
                "tone": "error" if is_alert else "success",
            }

        if "mobility_safety" in steps_done or (is_scripted and "health_adls" in (staging.get("milestones_completed") or [])):
            is_live_session = (not is_scripted) and int(staging.get("conversation_step", 0)) == 0
            if is_live_session:
                mob_val = str(staging.get("live_mobility_summary") or "Mobility & Fall Screen Complete")
                fall_detail = str(staging.get("live_falls_summary") or "Mobility & fall precautions noted")
            else:
                mob_val = str(staging.get("mobility_diet") or "Mobility & Fall Screen Complete")
                fall_detail = str((staging.get("idva_form_2026") or {}).get("recent_falls") or "Fall & safety precautions reviewed")
            has_fall_alert = (
                is_scripted
                or ("fall" in fall_detail.lower() and "no recent fall" not in fall_detail.lower() and "precautions noted" not in fall_detail.lower())
                or ("stumble" in fall_detail.lower())
            )
            captured["mobility_safety"] = {
                "key": "mobility_safety",
                "label": "Mobility, Diet & Safety",
                "icon": "accessible",
                "value": mob_val,
                "detail": fall_detail,
                "tone": "warning" if has_fall_alert else "success",
            }

        req_docs = (staging.get("idva_form_2026") or {}).get("required_docs") or {}
        attached_names = []
        if req_docs.get("dd214"):
            attached_names.append("DD-214")
        if req_docs.get("hp_90d"):
            attached_names.append("H&P + 90-Day Notes")
        if req_docs.get("poa_directives"):
            attached_names.append("POA / Directives")
        if req_docs.get("financial_insurance"):
            attached_names.append("Financial / VA & Medicare")
        if req_docs.get("dependent_proof"):
            attached_names.append("Dependent / Gold Star Proof")
        if attached_names:
            captured["documents"] = {
                "key": "documents",
                "label": "Uploaded Packet Documents",
                "icon": "folder_open",
                "value": ", ".join(attached_names),
                "detail": f"{len(staging.get('uploaded_media') or []) or len(attached_names)} uploaded file(s) verified",
                "tone": "success" if len(attached_names) >= 3 else "secondary",
            }
        else:
            captured.pop("documents", None)

    def _build_live_extracted_facts(self, staging: dict[str, Any]) -> list[dict[str, str]]:
        """Assemble ordered live-extracted fact cards populated strictly from spoken intake & docs."""
        captured: dict[str, dict[str, str]] = staging.get("captured_facts") or {}
        ordered_keys = (
            "veteran_name",
            "military_service",
            "il_residency",
            "target_homes",
            "poa_contact",
            "benefits_va",
            "meds_allergies",
            "mobility_safety",
            "documents",
        )
        facts: list[dict[str, str]] = []
        for k in ordered_keys:
            item = captured.get(k)
            if item and item.get("value"):
                facts.append(item)
        return facts

    def _first_name_for_voice(self, staging: dict[str, Any]) -> str:
        captured = staging.get("captured_facts") or {}
        if "veteran_name" not in captured:
            return ""
        raw_val = str(captured["veteran_name"].get("value") or "").strip()
        if not raw_val:
            return ""
        if "," in raw_val:
            return raw_val.split(",")[-1].strip().split()[0]
        return raw_val.split()[0]

    def _next_single_intake_question(
        self,
        steps_done: set[str],
        req_docs: dict[str, Any],
        homes_phrase: str,
        care_label: str,
        language: str,
        first_name: str = "",
    ) -> dict[str, str]:
        """Return strictly ONE warm, human, single-topic question at a time."""
        subj = first_name or "the veteran"
        single_steps: list[tuple[str, str, dict[str, str]]] = [
            (
                "veteran_name",
                "Hi there! Welcome to Illinois Veterans' Homes. Who are we applying for today?",
                {
                    "es": "Hola, bienvenido a los Hogares de Veteranos de Illinois. ¿Para quién estamos aplicando hoy?",
                    "pl": "Dzień dobry, witamy w Illinois Veterans' Homes. Dla kogo składamy dziś wniosek?",
                    "tl": "Kumusta, maligayang pagdating sa Illinois Veterans' Homes. Para kanino po tayo nag-aapply ngayon?",
                    "zh": "您好，欢迎使用伊利诺伊州退伍军人之家。请问今天为哪位退伍军人申请？",
                },
            ),
            (
                "military_service",
                f"Which branch of the military did {subj} serve in?",
                {
                    "es": "¿En qué rama militar sirvió y en qué época?",
                    "pl": "W jakim rodzaju sił zbrojnych służył weteran?",
                    "tl": "Sa anong sangay ng militar po siya naglingkod?",
                    "zh": "请问他在哪一支军种服役？",
                },
            ),
            (
                "il_residency",
                f"Has {subj} lived in Illinois for the past 12 months, or enlisted from here?",
                {
                    "es": "¿Ha vivido en Illinois durante los últimos 12 meses, o se enlistó aquí?",
                    "pl": "Czy mieszka w Illinois od co najmniej 12 miesięcy?",
                    "tl": "Nanirahan po ba siya sa Illinois nitong nakaraang 12 buwan?",
                    "zh": "请问他在过去12个月是否一直居住在伊利诺伊州？",
                },
            ),
            (
                "homes_confirm",
                f"I see {homes_phrase} selected for {care_label}. Would you like to keep those homes, or change any?",
                {
                    "es": f"Veo seleccionados {homes_phrase} para {care_label}. ¿Desea mantener esos hogares o cambiar alguno?",
                    "pl": f"Widzę wybrane ośrodki: {homes_phrase}. Czy zostawiamy ten wybór?",
                    "tl": f"Napili po ang {homes_phrase}. Pananatilihin po ba natin ito?",
                    "zh": f"目前已选择{homes_phrase}的{care_label}，请问保持这些选择吗？",
                },
            ),
            (
                "poa_contact",
                "Who should we list as the main family contact or Power of Attorney?",
                {
                    "es": "¿A quién debemos registrar como contacto familiar principal o Poder Notarial?",
                    "pl": "Kogo wpisać jako główną osobę kontaktową lub pełnomocnika?",
                    "tl": "Sino po ang ililista nating pangunahing contact ng pamilya?",
                    "zh": "请问哪位家属作为主要联系人或医疗授权代表？",
                },
            ),
            (
                "benefits_va",
                f"Does {subj} have Medicare Part A and B, or a VA disability rating?",
                {
                    "es": "¿Tiene Medicare Parte A y B, o alguna calificación de discapacidad de VA?",
                    "pl": "Czy weteran ma Medicare część A i B lub orzeczenie VA?",
                    "tl": "Mayroon po bang Medicare Part A at B o VA disability rating?",
                    "zh": "请问是否有联邦医疗保险A和B部分，或退伍军人残障评级？",
                },
            ),
            (
                "meds_allergies",
                f"Does {subj} have any medication allergies or daily prescriptions nursing should know about?",
                {
                    "es": "¿Tiene alguna alergia a medicamentos o recetas diarias que enfermería deba saber?",
                    "pl": "Czy są jakieś alergie na leki lub stałe recepty?",
                    "tl": "Mayroon po bang allergy sa gamot o araw-araw na reseta?",
                    "zh": "请问有哪些药物过敏史或每日常用处方？",
                },
            ),
            (
                "mobility_safety",
                f"Last quick question — does {subj} use a walker or wheelchair, or have any recent falls?",
                {
                    "es": "Última pregunta rápida: ¿usa andador o silla de ruedas, o ha tenido alguna caída reciente?",
                    "pl": "Ostatnie pytanie: czy weteran korzysta z balkonika lub wózka i czy były upadki?",
                    "tl": "Huling tanong — gumagamit po ba siya ng walker o wheelchair, o natumba kamakailan?",
                    "zh": "最后一个简单问题：平时是否使用助行器或轮椅，近期有没有跌倒过？",
                },
            ),
        ]

        for step_id, en_prompt, tr_map in single_steps:
            if step_id not in steps_done:
                return {
                    "step": step_id,
                    "en": en_prompt,
                    "tr": tr_map.get(language, "") if language != "en" else "",
                }

        missing_docs = []
        if not req_docs.get("dd214"):
            missing_docs.append("DD-214")
        if not req_docs.get("hp_90d"):
            missing_docs.append("recent H&P notes")
        if not req_docs.get("poa_directives"):
            missing_docs.append("POA")
        if missing_docs:
            return {
                "step": "packet_docs",
                "en": f"That covers everything from the interview! Whenever you're ready, just attach the {', '.join(missing_docs)} below to submit your packets.",
                "tr": (
                    "¡Eso completa toda la entrevista! Cuando esté listo, adjunte los documentos abajo para enviar sus paquetes."
                    if language == "es"
                    else ""
                ),
            }
        return {
            "step": "ready",
            "en": f"Everything looks complete for {homes_phrase}! Go ahead and click Generate and Submit Packets whenever you're ready.",
            "tr": (
                f"¡Todo está listo para {homes_phrase}! Haga clic en Generar y Enviar Paquetes cuando esté listo."
                if language == "es"
                else ""
            ),
        }

    def _build_intake_guide_reply(
        self,
        state: dict[str, Any],
        staging: dict[str, Any],
        user_text: str,
        badges: list[str],
        language: str,
        is_opening: bool = False,
    ) -> dict[str, Any]:
        """Generate a warm, natural, single-question spoken ValorCare Intake Guide reply."""
        rules_eval = self._evaluate_staging_rules(staging)
        multi_eval = self._evaluate_multi_home(staging)
        steps_done = set(staging.get("intake_steps_done") or [])
        req_docs = (staging.get("idva_form_2026") or {}).get("required_docs") or {}
        homes_phrase = self._format_selected_homes_phrase(staging)
        care_label = CARE_LEVEL_LABELS.get(str(staging.get("care_level_code") or "skilled_nursing"), "Skilled Nursing")
        first_name = self._first_name_for_voice(staging)
        clock = state["shift_info"]["clock_display"].split(" ")[0]
        lower = (user_text or "").lower()

        next_q = self._next_single_intake_question(
            steps_done=steps_done,
            req_docs=req_docs,
            homes_phrase=homes_phrase,
            care_label=care_label,
            language=language,
            first_name=first_name,
        )
        staging["last_asked_step"] = next_q["step"]

        if is_opening:
            if steps_done and next_q["step"] != "veteran_name":
                prefix_en = (
                    f"Hi there! I've already extracted {first_name}'s details from your uploaded documents. "
                    if first_name
                    else "Hi there! I've already extracted details from your uploaded documents. "
                )
                en_text = prefix_en + next_q["en"]
                tr_text = next_q["tr"]
            else:
                en_text = next_q["en"]
                tr_text = next_q["tr"]
        else:
            # Check if the user asked a direct policy / cost / waitlist / eligibility question
            direct_answer = ""
            if any(k in lower for k in ("cost", "fee", "how much", "pay", "asset", "price", "money")):
                direct_answer = (
                    "Monthly charges are based only on income, never assets, capped at $1,659 a month, "
                    "and veterans rated 70 percent or higher pay $0 per month. "
                )
            elif any(k in lower for k in ("waitlist", "wait list", "how long", "wait time", "line")):
                wl_sum = self._recompute_waitlists(state)
                sel = staging.get("selected_homes") or [staging.get("home_id") or "quincy"]
                wl_parts = [
                    f"{wl_sum[h]['short_name'].replace(' Home', '')} has {wl_sum[h]['total_waitlisted']} waiting"
                    for h in sel
                    if h in wl_sum
                ]
                direct_answer = (
                    "Waitlists move first-come, first-served within each priority tier. "
                    + ("Right now, " + ", and ".join(wl_parts) + ". " if wl_parts else "")
                )
            elif any(k in lower for k in ("spouse", "widow", "independent living", "domiciliary")) and "?" in lower:
                direct_answer = (
                    "Qualifying spouses and Independent Living apartments are offered at Quincy and Anna, "
                    "while Chicago, LaSalle, and Manteno serve Veterans and Gold Star families. "
                )
            elif any(k in lower for k in ("what document", "what do we need", "required doc", "paperwork")):
                direct_answer = (
                    "Each home needs the DD-214, a recent H&P with 90 days of nursing notes, and POA documents. "
                )

            # Natural varied human transitions (never repetitive robotic templates!)
            turn_idx = len(staging.get("conversation_turns") or [])
            varied_acks = [
                f"Wonderful, let's get {first_name}'s application going. " if first_name else "Wonderful, let's get this started. ",
                "Thanks so much for sharing that. ",
                "Sounds great. ",
                "Perfect, I've got that down. ",
                "Really appreciate that. ",
                "Great, all noted. ",
            ]
            ack = ""
            va_pct = int((staging.get("rule_signals") or {}).get("va_rating_pct") or 0)
            if va_pct >= 70 and any("VA " in b for b in badges):
                ack = f"That's great news — a VA rating of {va_pct} percent qualifies for $0 per month in nursing home care. "
            elif not direct_answer:
                ack = varied_acks[turn_idx % len(varied_acks)]

            # Surface live home/statutory rule alerts naturally if triggered
            rule_voice = ""
            if rules_eval.get("status") == "EXCLUDED":
                rule_voice = rules_eval.get("detail", "") + " "
            elif rules_eval.get("status") == "REDIRECT_HOME":
                sug_names = " or ".join(s["short_name"].replace(" Home", "") for s in rules_eval.get("suggested_homes", [])[:2])
                rule_voice = (
                    f"Just a quick heads-up: {rules_eval.get('detail', '')} "
                    + (f"We can switch to {sug_names} instead. " if sug_names else "")
                )
            elif not multi_eval.get("can_submit_all_selected") and multi_eval.get("ineligible_selected_homes"):
                bad_names = ", ".join(h["short_name"].replace(" Home", "") for h in multi_eval["ineligible_selected_homes"])
                rule_voice = f"Just a quick note: {bad_names} doesn't accept this category, so Quincy and Anna are the eligible choices. "

            en_text = (direct_answer + ack + rule_voice + next_q["en"]).strip()
            tr_text = next_q["tr"]

            if self.settings.demo_mode.upper() == "LIVE" and language != "en":
                try:
                    gen = EnterpriseGeminiService(self.settings).answer_general_query(
                        question=(
                            f"You are a warm, empathetic Illinois Veterans' Homes admissions coordinator speaking aloud. "
                            f"The family just said: \"{user_text}\". "
                            f"Acknowledge briefly in a few natural human words, answer any question they asked, and ask ONLY this single next question: \"{next_q['en']}\". "
                            f"Keep your reply to 1–2 short natural sentences and NEVER ask multiple questions."
                        ),
                        role="staff",
                        language=language,
                        portal_context={"homes": homes_phrase, "care_level": care_label},
                    )
                    live_en = gen["reply"].get("answer_en", "").strip()
                    live_tr = gen["reply"].get("translated_reply", "").strip()
                    if live_en:
                        en_text = live_en
                    if live_tr and language != "en":
                        tr_text = live_tr
                except Exception:
                    pass

        speak_lang = language if (language != "en" and tr_text) else "en"
        speak_text = tr_text if speak_lang != "en" else en_text

        return {
            "id": f"turn-{len(staging.get('conversation_turns') or []) + 1}",
            "speaker": "guide",
            "speaker_label": "ValorCare Intake Guide",
            "time": clock,
            "spoken_text": en_text,
            "translated_text": tr_text,
            "speak_text": speak_text,
            "speak_lang": speak_lang,
            "step_asked": next_q["step"],
            "extracted_badges": [],
        }

    def process_intake_conversation_turn(
        self,
        speaker: str = "auto",
        text: str = "",
        language: str = "en",
        advance_script: bool = False,
        start_session: bool = False,
        auto_respond: bool = True,
        home_id: str | None = None,
        applicant_type: str | None = None,
        care_level: str | None = None,
    ) -> dict[str, Any]:
        """Process a seamless two-way intake turn and auto-extract structured IDVA rule signals."""
        state = self._load_state()
        staging = state["intake_staging"]
        form26: dict[str, Any] = staging.setdefault("idva_form_2026", {})
        signals: dict[str, Any] = staging.setdefault(
            "rule_signals",
            {
                "active_duty_verified": False,
                "acdutra_only": False,
                "wartime_priority": False,
                "il_residency_verified": False,
                "medicare_ab_verified": False,
                "va_rating_pct": 0,
                "clinical_exclusions": [],
            },
        )
        if home_id:
            staging["home_id"] = home_id.strip().lower()
        if applicant_type and applicant_type.strip().lower() in APPLICANT_LABELS:
            staging["applicant_type"] = applicant_type.strip().lower()
            form26["applicant_status"] = APPLICANT_LABELS[staging["applicant_type"]]
        if care_level and care_level.strip().lower() in CARE_LEVEL_LABELS:
            staging["care_level_code"] = care_level.strip().lower()
            form26["care_level_applied"] = CARE_LEVEL_LABELS[staging["care_level_code"]]
        target_h = next((h for h in state["homes"] if h["id"] == staging["home_id"]), None)
        if target_h:
            staging["wing_bed"] = self._select_matching_wing_bed(
                target_h, str(staging.get("care_level_code") or "skilled_nursing")
            )
        staging["language"] = language

        turns: list[dict[str, Any]] = staging.setdefault("conversation_turns", [])
        extracted: set[str] = set(staging.setdefault("extracted_fields", []))
        milestones: set[str] = set(staging.setdefault("milestones_completed", []))
        clock = state["shift_info"]["clock_display"].split(" ")[0]
        active_profile = get_home_profile(staging["home_id"])

        if advance_script:
            scripted = staging.get("scripted_next_turns") or []
            idx = int(staging.get("conversation_step", 0))
            if 0 <= idx < len(scripted):
                tmpl = scripted[idx]
                spk = tmpl["speaker"]
                if spk in ("staff", "nurse"):
                    spoken = tmpl["spoken_text"].replace(
                        "Quincy Veterans' Home", active_profile["full_name"]
                    )
                    translated = (tmpl.get("translated_by_lang") or {}).get(language, "").replace(
                        "Quincy", active_profile["short_name"].replace(" Home", "")
                    )
                else:
                    spoken = (tmpl.get("spoken_by_lang") or {}).get(language, tmpl["translated_text"])
                    translated = tmpl["translated_text"] if language != "en" else ""
                for key in tmpl.get("extract_keys", []):
                    extracted.add(key)
                for ms in tmpl.get("milestones", []):
                    milestones.add(ms)
                if "eligibility" in tmpl.get("milestones", []):
                    signals["active_duty_verified"] = True
                    signals["wartime_priority"] = True
                    signals["il_residency_verified"] = True
                if "benefits_directives" in tmpl.get("milestones", []):
                    signals["medicare_ab_verified"] = True
                    signals["va_rating_pct"] = max(int(signals.get("va_rating_pct") or 0), 40)
                turns.append(
                    {
                        "id": f"turn-{len(turns) + 1}",
                        "speaker": spk,
                        "speaker_label": tmpl["speaker_label"],
                        "time": tmpl.get("time", clock),
                        "spoken_text": spoken,
                        "translated_text": translated,
                        "extracted_badges": list(tmpl.get("extracted_badges", [])),
                    }
                )
                staging["conversation_step"] = idx + 1
                staging["extracted_fields"] = sorted(extracted)
                staging["milestones_completed"] = sorted(milestones)
                if spk not in ("staff", "nurse"):
                    script_steps = set(staging.get("intake_steps_done") or [])
                    if "eligibility" in tmpl.get("milestones", []):
                        script_steps.update({"veteran_name", "military_service", "il_residency", "homes_confirm", "poa_contact"})
                    if "benefits_directives" in tmpl.get("milestones", []):
                        script_steps.add("benefits_va")
                    if "health_adls" in tmpl.get("milestones", []):
                        script_steps.update({"meds_allergies", "mobility_safety"})
                    staging["intake_steps_done"] = sorted(script_steps)
                    self._sync_captured_facts(staging, script_steps, spoken, is_scripted=True)
                staging["rules_evaluation"] = self._evaluate_staging_rules(staging)
                self._save_state(state)
                return {
                    "turn": turns[-1],
                    "remaining_scripted": max(len(scripted) - (idx + 1), 0),
                    "rules_evaluation": staging["rules_evaluation"],
                }

        if start_session:
            guide_turn = self._build_intake_guide_reply(
                state=state,
                staging=staging,
                user_text="",
                badges=[],
                language=language,
                is_opening=True,
            )
            if not turns or turns[-1].get("speaker") != "guide":
                turns.append(guide_turn)
            else:
                guide_turn = turns[-1]
            staging["rules_evaluation"] = self._evaluate_staging_rules(staging)
            staging["multi_home_evaluation"] = self._evaluate_multi_home(staging)
            self._save_state(state)
            return {
                "turn": guide_turn,
                "assistant_reply": guide_turn,
                "remaining_scripted": 0,
                "rules_evaluation": staging["rules_evaluation"],
            }

        raw = text.strip()
        if not raw:
            staging["rules_evaluation"] = self._evaluate_staging_rules(staging)
            self._save_state(state)
            return {
                "turn": None,
                "assistant_reply": None,
                "remaining_scripted": 0,
                "rules_evaluation": staging["rules_evaluation"],
            }

        lower = raw.lower()
        # In live two-way voice mode (auto_respond=True), natural spoken inputs are the participant talking
        # with the ValorCare Intake Guide (whether giving details or asking a question).
        resolved_speaker = speaker
        if speaker == "auto":
            resolved_speaker = "family" if auto_respond else (
                "staff"
                if (
                    raw.endswith("?")
                    or lower.startswith(("what ", "does ", "do you", "can you", "how ", "welcome", "let's confirm", "tell us", "any "))
                )
                else "family"
            )

        is_staff = resolved_speaker in ("staff", "nurse", "guide")
        translated = ""
        badges: list[str] = []

        if self.settings.demo_mode.upper() == "LIVE" and language != "en":
            target_lang = language if is_staff else "en"
            gen = EnterpriseGeminiService(self.settings).answer_general_query(
                question=f"Translate faithfully for a veterans' home intake conversation into '{target_lang}': {raw}",
                role="staff",
                language=target_lang,
                portal_context={"veteran": staging["full_name"], "home": active_profile["full_name"]},
            )
            translated = gen["reply"].get("translated_reply") or gen["reply"].get("answer_en") or ""
        else:
            if is_staff and language != "en":
                lang_tag = {"es": "Español", "pl": "Polski", "tl": "Tagalog", "zh": "中文"}.get(language, language.upper())
                translated = f"[{lang_tag}] {raw}"
            elif not is_staff and language != "en":
                translated = raw

        steps_done: set[str] = set(staging.setdefault("intake_steps_done", []))
        last_asked = str(staging.get("last_asked_step") or "")
        is_pure_question = raw.endswith("?") and any(
            k in lower for k in ("how much", "what is the cost", "waitlist", "how long", "what document", "can a spouse")
        )

        # Extract concrete statewide + home-specific IDVA rules signals from ANY turn
        if not is_staff:
            # Strip spoken disfluencies ("uh", "um", "er", "ah", "hmm") before extracting veteran name
            _VOICE_FILLER_RE = re.compile(r",?\s*\b(?:u+h+|u+m+|e+r+m?|a+h+|h+m+m*|m+m+)\b,?", re.IGNORECASE)
            _NAME_STOPWORDS = {
                "the", "a", "an", "my", "father", "dad", "husband", "wife", "mom", "mother",
                "is", "are", "was", "for", "it", "its", "it's", "name", "named", "called",
                "his", "her", "their", "applying", "veteran", "veteran's", "applicant",
                "patient", "resident", "this", "he", "she", "yes", "yeah", "ok", "okay",
                "well", "so", "like", "hi", "hello", "sir", "ma'am", "uh", "um", "er", "ah",
            }
            name_clean_raw = " ".join(_VOICE_FILLER_RE.sub(" ", raw).split()).strip()

            # Only capture/overwrite Veteran's name when not answering the Family Contact / POA question
            # (unless the speaker explicitly says "veteran's name is ..." / "veteran name is ...")
            is_explicit_veteran_name = bool(
                re.search(r"(?i:\b(?:the\s+)?veteran(?:'s)?\s+name\s+is|\bveteran\s+is\b|\bapplying\s+for\b)", name_clean_raw)
            )
            should_capture_veteran_name = (
                last_asked != "poa_contact"
                and ("veteran_name" not in steps_done or last_asked == "veteran_name" or is_explicit_veteran_name)
            )

            if should_capture_veteran_name:
                # Optional spoken veteran name capture (e.g., "the veteran name is Raymond Smith" / "My father is Robert Vance")
                name_m = re.search(
                    r"(?i:(?:the\s+)?veteran(?:'s)?\s+name\s+is|name\s+is|named|called|veteran\s+is|applying\s+for|"
                    r"my\s+(?:father|dad|husband|wife|mom|mother)(?:'s\s+name)?\s+is|he\s+is|she\s+is)"
                    r"\s+([A-Za-z][a-z]+(?:\s+[A-Za-z]\.?)?\s+[A-Za-z][a-z]+)",
                    name_clean_raw,
                )
                if not name_m and last_asked == "veteran_name" and not is_pure_question:
                    name_m = re.search(r"\b([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+)\b", name_clean_raw)

                captured_parts: list[str] = []
                if name_m:
                    captured_parts = [
                        w.strip(".,!?").title()
                        for w in name_m.group(1).split()
                        if w.lower().strip(".,!?") not in _NAME_STOPWORDS
                    ]

                if len(captured_parts) >= 2:
                    spoken_name = " ".join(captured_parts[:3])
                    staging["full_name"] = f"{captured_parts[-1]}, {' '.join(captured_parts[:-1])}"
                    extracted.add("identity")
                    steps_done.add("veteran_name")
                    badges.append(f"Veteran: {spoken_name}")
                elif last_asked == "veteran_name" and not is_pure_question and len(name_clean_raw.split()) >= 1:
                    # Even lowercase speech-to-text like "raymond smith" advances cleanly without keeping filler words
                    cleaned_words = [
                        w.strip(".,!?")
                        for w in name_clean_raw.split()
                        if w.lower().strip(".,!?") not in _NAME_STOPWORDS and len(w.strip(".,!?")) >= 2
                    ]
                    if len(cleaned_words) >= 2:
                        spoken_name = " ".join(w.title() for w in cleaned_words[:3])
                        parts = spoken_name.split()
                        staging["full_name"] = f"{parts[-1]}, {' '.join(parts[:-1])}"
                        badges.append(f"Veteran: {spoken_name}")
                        steps_done.add("veteran_name")
                        extracted.add("identity")

            # Multi-home target extraction during natural voice/text intake
            home_patterns = [
                ("quincy", ("quincy",)),
                ("lasalle", ("lasalle", "la salle")),
                ("manteno", ("manteno",)),
                ("chicago", ("chicago",)),
                ("anna", ("anna",)),
            ]
            mentioned_homes = [
                hid for hid, kws in home_patterns if any(re.search(rf"\b{kw}\b", lower) for kw in kws)
            ]
            if mentioned_homes and (
                len(mentioned_homes) >= 2
                or last_asked == "homes_confirm"
                or any(k in lower for k in ("apply", "applying", "home", "homes", "location", "solicitar", "just", "only", "add"))
            ):
                staging["selected_homes"] = mentioned_homes
                staging["home_id"] = mentioned_homes[0]
                steps_done.add("homes_confirm")
                names = ", ".join(get_home_profile(h)["short_name"].replace(" Home", "") for h in mentioned_homes)
                badges.append(f"Selected Homes: {names}")
            elif last_asked == "homes_confirm" and not is_pure_question and any(
                k in lower for k in ("yes", "yeah", "yep", "keep", "good", "fine", "correct", "sure", "okay", "ok", "sí", "si")
            ):
                steps_done.add("homes_confirm")
                badges.append("Homes Confirmed")

            # Applicant category detection (Spouse / Widow(er) vs. Gold Star Family)
            if any(k in lower for k in ("gold star", "estrella de oro")):
                staging["applicant_type"] = "gold_star_parent"
                form26["applicant_status"] = APPLICANT_LABELS["gold_star_parent"]
                badges.append("Gold Star Family")
            elif any(k in lower for k in ("applying as spouse", "widow", "widower", "my wife is applying", "spouse admission", "non-veteran spouse")):
                staging["applicant_type"] = "spouse"
                form26["applicant_status"] = APPLICANT_LABELS["spouse"]
                badges.append("Applicant: Spouse / Widow(er)")

            # Care level detection
            if any(k in lower for k in ("prince home", "homeless program", "unhoused")):
                staging["care_level_code"] = "prince_home"
                form26["care_level_applied"] = CARE_LEVEL_LABELS["prince_home"]
                badges.append("Prince Home Inquiry")
            elif any(k in lower for k in ("independent living", "domiciliary", "vida independiente")):
                staging["care_level_code"] = "independent_living"
                form26["care_level_applied"] = CARE_LEVEL_LABELS["independent_living"]
                staging["care_level"] = "Independent Living (Domiciliary)"
                badges.append("Independent Living")
            elif any(k in lower for k in ("memory care", "dementia", "alzheimer", "cuidado de la memoria")):
                staging["care_level_code"] = "memory_care"
                form26["care_level_applied"] = CARE_LEVEL_LABELS["memory_care"]
                staging["care_level"] = "Memory Care • Full Code"
                badges.append("Memory Care")
            elif any(k in lower for k in ("skilled nursing", "enfermería especializada")):
                staging["care_level_code"] = "skilled_nursing"
                form26["care_level_applied"] = CARE_LEVEL_LABELS["skilled_nursing"]
                badges.append("Skilled Nursing")

            # Hard statewide clinical exclusions (all 5 homes)
            excl_list = set(signals.get("clinical_exclusions") or [])
            if any(k in lower for k in ("ventilator", "vent-dependent", "mechanical ventilation")) and "no ventilator" not in lower:
                excl_list.add("ventilator")
                badges.append("Scope Alert: Ventilator Care")
            if any(k in lower for k in ("acute psychiatric", "psychiatric care", "inpatient psych")) and "no psychiatric" not in lower:
                excl_list.add("psychiatric")
                badges.append("Scope Alert: Psychiatric Care")
            if any(k in lower for k in ("substance abuse", "active detox", "alcohol rehab", "drug treatment")) and "no substance" not in lower:
                excl_list.add("substance_abuse")
                badges.append("Scope Alert: Substance Care")
            signals["clinical_exclusions"] = sorted(excl_list)

            # ACDUTRA-only guard (20 ILCS 2805/2.01)
            if any(k in lower for k in ("acdutra", "training only", "weekend drills only")):
                signals["acdutra_only"] = True
                badges.append("Verify DD-214: ACDUTRA Flag")

        if any(k in lower for k in ("army", "navy", "marine", "air force", "coast guard", "vietnam", "korea", "gulf", "wwii", "oef", "oif", "illinois", "12 month", "resident", "ejército", "honorable")):
            extracted.add("identity")
            if any(k in lower for k in ("army", "navy", "marine", "air force", "coast guard", "honorable", "active duty", "ejército", "vietnam", "korea", "wwii", "gulf", "oef", "oif")):
                signals["active_duty_verified"] = True
                steps_done.add("military_service")
            if any(k in lower for k in ("vietnam", "korea", "wwii", "gulf", "oef", "oif", "wartime", "combat")):
                signals["wartime_priority"] = True
                badges.append("Wartime Waitlist Priority")
            if any(k in lower for k in ("illinois", "12 month", "20 year", "30 year", "enlisted in il", "lived here", "born here")):
                signals["il_residency_verified"] = True
                steps_done.add("il_residency")
                badges.append("IL Residency Verified")
            if "military_service" in steps_done or "il_residency" in steps_done:
                milestones.add("eligibility")

        if any(k in lower for k in ("daughter", "son", "wife", "husband", "spouse", "sister", "brother", "emergency", "contact", "poa", "power of attorney")):
            milestones.add("family_care")
            steps_done.add("poa_contact")
            extracted.add("poa")
            is_live_session = int(staging.get("conversation_step", 0)) == 0
            if last_asked == "poa_contact" and not is_pure_question:
                staging["poa"] = raw[:80]
                badges.append("Emergency Contact / POA")
            elif is_live_session:
                rel_map = [
                    ("Daughter", "daughter"),
                    ("Son", "son"),
                    ("Spouse", "wife"),
                    ("Spouse", "husband"),
                    ("Spouse", "spouse"),
                    ("Sister", "sister"),
                    ("Brother", "brother"),
                ]
                rel_lbl = next((lbl for lbl, kw in rel_map if kw in lower), "Family Representative")
                role_lbl = "Healthcare POA" if ("poa" in lower or "power of attorney" in lower) else "Emergency Contact"
                staging["poa"] = f"{rel_lbl} ({role_lbl})"
                badges.append(f"{rel_lbl} • {role_lbl}")
        elif any(k in lower for k in ("skilled nursing", "independent living", "memory care")):
            milestones.add("family_care")
            steps_done.add("homes_confirm")

        va_pct_match = re.search(r"(\d{2,3})\s*(?:%|percent\b)", lower)
        if va_pct_match and any(k in lower for k in ("va", "disability", "rating", "service-connected", "discapacidad")):
            pct_val = min(int(va_pct_match.group(1)), 100)
            signals["va_rating_pct"] = pct_val
            form26["va_claim_rating"] = f"VA Service-Connected Rating: {pct_val}%"
            if pct_val >= 70:
                badges.append(f"VA {pct_val}% → $0/mo (38 CFR § 51.41)")
            else:
                badges.append(f"VA Rating: {pct_val}%")
            milestones.add("benefits_directives")
            steps_done.add("benefits_va")
            extracted.add("benefits")

        if any(k in lower for k in ("medicare", "va rating", "disability", "pension", "aid and attendance", "social security", "living will", "power of attorney", "poa", "guardianship", "poder notarial")):
            milestones.add("benefits_directives")
            steps_done.add("benefits_va")
            extracted.add("benefits")
            if "medicare" in lower:
                signals["medicare_ab_verified"] = True
                badges.append("Medicare Part A & B")
            if "poa" in lower or "power of attorney" in lower or "living will" in lower:
                badges.append("Advance Directives Noted")

        allergy_m = re.search(
            r"allerg(?:ic|y|ies|ico)\s+(?:to|a)\s+([A-Za-z0-9\s-]{2,32}?)(?=\s*(?:,|\.|;|\band\s+(?:uses|takes|has|is|needs|gets|he|she|we|no|not)\b|\buses\b|\btakes\b|\bwith\b|$))",
            raw,
            re.IGNORECASE,
        )
        if allergy_m:
            found_allergy = allergy_m.group(1).strip(" .,")
            is_live_session = int(staging.get("conversation_step", 0)) == 0
            if is_live_session:
                live_allergies: list[str] = list(staging.get("live_allergies") or [])
                if found_allergy.lower() not in [a.lower() for a in live_allergies]:
                    live_allergies.append(found_allergy)
                staging["live_allergies"] = live_allergies
                staging["allergies"] = ", ".join(live_allergies)
            else:
                if found_allergy.lower() not in staging["allergies"].lower():
                    staging["allergies"] = f"{staging['allergies']}, {found_allergy}" if staging["allergies"] else found_allergy
            extracted.add("allergies")
            milestones.add("health_adls")
            steps_done.add("meds_allergies")
            badges.append(f"Allergy: {found_allergy}")

        if any(k in lower for k in ("walker", "andador", "cane", "wheelchair", "assist", "mobility", "balkonik", "hearing aid", "oxygen", "fall", "fell", "stumble", "tb", "pneumovax", "vaccine")):
            live_mob_parts: list[str] = list(staging.get("live_mobility_parts") or [])
            if "wheelchair" in lower:
                staging["mobility_diet"] = "Wheelchair 1-Assist • " + staging["mobility_diet"].split("•")[-1].strip()
                form26["dme_equipment"] = "Wheelchair, Reading Glasses"
                if "Wheelchair Assist" not in live_mob_parts:
                    live_mob_parts.append("Wheelchair Assist")
                badges.append("Wheelchair Assist")
            elif "cane" in lower:
                staging["mobility_diet"] = "Cane Supervised • " + staging["mobility_diet"].split("•")[-1].strip()
                form26["dme_equipment"] = "Cane"
                if "Cane Supervised" not in live_mob_parts:
                    live_mob_parts.append("Cane Supervised")
                badges.append("Cane Supervised")
            elif "walker" in lower or "andador" in lower:
                if "Walker Assist" not in live_mob_parts:
                    live_mob_parts.append("Walker Assist")
                badges.append("Walker Assist")
            if "oxygen" in lower and "Supplemental Oxygen" not in live_mob_parts:
                live_mob_parts.append("Supplemental Oxygen")
            if "hearing aid" in lower and "Hearing Aids" not in live_mob_parts:
                live_mob_parts.append("Hearing Aids")
            if any(k in lower for k in ("no fall", "no recent fall", "hasn't fallen", "never fallen", "no falls")):
                staging["live_falls_summary"] = "No recent falls reported"
            elif any(k in lower for k in ("fall", "fell", "stumble", "tropiezo")):
                staging["live_falls_summary"] = "Recent fall / stumble noted — fall precautions active"
                badges.append("Fall Precaution")
            if "tb" in lower or "pneumovax" in lower or "vaccine" in lower:
                badges.append("TB & Pneumovax Current")
            if live_mob_parts:
                staging["live_mobility_parts"] = live_mob_parts
                staging["live_mobility_summary"] = " • ".join(live_mob_parts)
            extracted.add("mobility")
            milestones.add("health_adls")
            steps_done.add("mobility_safety")

        if any(k in lower for k in ("sodium", "sal", "diabetic", "thick", "puree", "swallow", "tragar", "liquid", "diet")):
            live_mob_parts = list(staging.get("live_mobility_parts") or [])
            if "thick" in lower:
                staging["swallow_note"] = "Nectar-Thick Liquids • Upright 30m"
                if "Nectar-Thick Liquids" not in live_mob_parts:
                    live_mob_parts.append("Nectar-Thick Liquids")
                badges.append("Nectar-Thick Liquids")
            elif "low" in lower or "sal" in lower or "sodium" in lower:
                if "Low-Sodium Diet" not in live_mob_parts:
                    live_mob_parts.append("Low-Sodium Diet")
                badges.append("Low-Sodium Diet")
            elif "diabetic" in lower:
                if "Diabetic Diet" not in live_mob_parts:
                    live_mob_parts.append("Diabetic Diet")
                badges.append("Diabetic Diet")
            if live_mob_parts:
                staging["live_mobility_parts"] = live_mob_parts
                staging["live_mobility_summary"] = " • ".join(live_mob_parts)
            extracted.add("diet")
            milestones.add("health_adls")

        if any(k in lower for k in ("pillow", "almohada", "music", "música", "coffee", "café", "sleep", "duerme", "comfort")):
            staging["comfort_notes"] = raw[:110]
            extracted.add("comfort")
            badges.append("Comfort Preference")

        known_meds = (
            "Lisinopril", "Furosemide", "Metformin", "Aspirin", "Carvedilol", "Insulin",
            "Atorvastatin", "Amlodipine", "Losartan", "Eliquis", "Apixaban", "Warfarin",
            "Metoprolol", "Gabapentin", "Omeprazole", "Levothyroxine", "Tamsulosin", "Donepezil",
        )
        matched_meds: list[str] = []
        for med_name in known_meds:
            m_dose = re.search(rf"\b({med_name}(?:\s+\d+(?:\.\d+)?\s*(?:mg|mcg|units))?)\b", raw, re.IGNORECASE)
            if m_dose:
                matched_meds.append(m_dose.group(1).strip())
        if matched_meds or any(k in lower for k in ("mg", "prescription", "medication", "daily pill")):
            if matched_meds:
                live_meds = list(staging.get("live_meds") or [])
                for mm in matched_meds:
                    if mm.lower() not in [x.lower() for x in live_meds]:
                        live_meds.append(mm)
                staging["live_meds"] = live_meds
            extracted.add("meds")
            milestones.add("health_adls")
            steps_done.add("meds_allergies")
            badges.append("Medication Mentioned")

        # Contextual advancement when user gives a crisp direct answer ("Yes", "No", "None", contact name, etc.)
        if not is_staff and last_asked and not is_pure_question:
            is_affirmative = any(k in lower for k in ("yes", "yeah", "yep", "correct", "sure", "true", "he has", "she has", "lived", "born", "sí", "si"))
            is_negative_or_none = any(k in lower for k in ("no ", "none", "nothing", "nope", "neither", "nkda", "no allergies", "no falls")) or lower.strip(".!?") == "no"
            if last_asked == "military_service" and last_asked not in steps_done:
                steps_done.add("military_service")
                signals["active_duty_verified"] = True
                milestones.add("eligibility")
                badges.append("Military Service Noted")
            elif last_asked == "il_residency" and (is_affirmative or is_negative_or_none):
                steps_done.add("il_residency")
                if is_affirmative:
                    signals["il_residency_verified"] = True
                    badges.append("IL Residency Confirmed")
                milestones.add("eligibility")
            elif last_asked == "poa_contact" and last_asked not in steps_done:
                steps_done.add("poa_contact")
                staging["poa"] = raw[:80]
                milestones.add("family_care")
                badges.append("Family Contact Noted")
            elif last_asked == "benefits_va" and (is_affirmative or is_negative_or_none):
                steps_done.add("benefits_va")
                if is_affirmative:
                    signals["medicare_ab_verified"] = True
                milestones.add("benefits_directives")
                badges.append("Benefits Noted")
            elif last_asked == "meds_allergies" and last_asked not in steps_done:
                steps_done.add("meds_allergies")
                if is_negative_or_none:
                    staging["allergies"] = "NKDA"
                    badges.append("No Known Allergies")
                milestones.add("health_adls")
            elif last_asked == "mobility_safety" and last_asked not in steps_done:
                steps_done.add("mobility_safety")
                milestones.add("health_adls")
                badges.append("Mobility & Fall Check Complete")

        if any(k in lower for k in ("dnr", "full code", "polst")):
            if "dnr" in lower:
                staging["care_level"] = "Skilled Nursing Care • DNR"
                badges.append("Code Status: DNR")
            extracted.add("identity")

        speaker_label = (
            "Admissions & Care Team"
            if is_staff
            else (
                "Hector Navarro (Veteran)"
                if resolved_speaker == "veteran"
                else f"{staging['poa'].split('•')[0].strip()} (Veteran / Family)"
            )
        )
        new_turn = {
            "id": f"turn-{len(turns) + 1}",
            "speaker": resolved_speaker,
            "speaker_label": speaker_label,
            "time": clock,
            "spoken_text": raw,
            "translated_text": translated,
            "extracted_badges": badges,
        }
        turns.append(new_turn)
        staging["extracted_fields"] = sorted(extracted)
        staging["milestones_completed"] = sorted(milestones)
        staging["intake_steps_done"] = sorted(steps_done)
        if not is_staff:
            self._sync_captured_facts(staging, steps_done, raw, is_scripted=False)
        staging["rules_evaluation"] = self._evaluate_staging_rules(staging)
        staging["multi_home_evaluation"] = self._evaluate_multi_home(staging)

        assistant_reply: dict[str, Any] | None = None
        if auto_respond and not is_staff:
            assistant_reply = self._build_intake_guide_reply(
                state=state,
                staging=staging,
                user_text=raw,
                badges=badges,
                language=language,
                is_opening=False,
            )
            turns.append(assistant_reply)

        self._save_state(state)
        return {
            "turn": new_turn,
            "assistant_reply": assistant_reply,
            "remaining_scripted": 0,
            "rules_evaluation": staging["rules_evaluation"],
        }

    def apply_va_live_enrichment(self, enrichment: dict[str, Any]) -> dict[str, Any]:
        """Hydrate intake_staging with live Federal VA Confirmation, Service History/Rating & FHIR R4 clinical data."""
        state = self._load_state()
        staging = state["intake_staging"]
        signals: dict[str, Any] = staging.setdefault("rule_signals", {})
        extracted: set[str] = set(staging.get("extracted_fields") or [])
        milestones: set[str] = set(staging.get("milestones_completed") or [])
        steps_done: set[str] = set(staging.get("intake_steps_done") or [])

        applicant_name = str(enrichment.get("applicant_name") or "").strip()
        if applicant_name:
            staging["full_name"] = applicant_name
            extracted.add("full_name")
            steps_done.add("veteran_name")

        conf_status = str(enrichment.get("confirmation_status") or "").upper()
        if conf_status == "CONFIRMED":
            signals["active_duty_verified"] = True
            milestones.add("eligibility")
            steps_done.add("military_service")

        hist = enrichment.get("service_history") or {}
        if hist.get("summary"):
            staging["service_era"] = str(hist["summary"])
            extracted.add("service_era")

        rating_pct = enrichment.get("combined_disability_rating")
        if rating_pct is not None:
            try:
                signals["va_rating_pct"] = int(rating_pct)
                milestones.add("benefits_directives")
                steps_done.add("benefits_va")
            except (TypeError, ValueError):
                pass

        fhir = enrichment.get("clinical_fhir") or {}
        conditions = [str(c) for c in (fhir.get("active_conditions") or []) if str(c).strip()]
        medications = [str(m) for m in (fhir.get("active_medications") or []) if str(m).strip()]
        allergies = [str(a) for a in (fhir.get("allergies") or []) if str(a).strip()]
        immunizations = [str(i) for i in (fhir.get("immunizations") or []) if str(i).strip()]

        if conditions:
            staging["diagnosis"] = ", ".join(conditions[:4])
            extracted.add("diagnosis")
            milestones.add("health_adls")
        if allergies:
            staging["allergies"] = ", ".join(allergies[:4])
            extracted.add("allergies")
        elif fhir.get("patient_icn"):
            staging["allergies"] = "No Known Drug Allergies (NKDA) per VA FHIR"
            extracted.add("allergies")
        if medications:
            staging["va_active_medications"] = medications
            steps_done.add("meds_allergies")
        if immunizations:
            staging["va_immunizations"] = immunizations

        staging["va_live_enrichment"] = enrichment
        staging["va_discrepancies"] = self._compute_va_discrepancies(staging, enrichment)
        self._apply_va_discrepancies_to_captured_facts(staging)
        staging["extracted_fields"] = sorted(extracted)
        staging["milestones_completed"] = sorted(milestones)
        staging["intake_steps_done"] = sorted(steps_done)
        staging["rules_evaluation"] = self._evaluate_staging_rules(staging)

        # Attach live VA verification badges to the latest user turn if present
        turns = staging.get("conversation_turns") or []
        va_badges = list(enrichment.get("badges") or [])
        if staging["va_discrepancies"]:
            va_badges.append(f"Review Needed: {len(staging['va_discrepancies'])} VA Mismatch(es)")
        if turns and va_badges:
            for turn in reversed(turns):
                if turn.get("speaker") not in ("staff", "nurse", "assistant"):
                    existing = list(turn.get("extracted_badges") or [])
                    for b in va_badges:
                        if b not in existing:
                            existing.append(b)
                    turn["extracted_badges"] = existing
                    break

        self._save_state(state)
        return {
            "ok": True,
            "va_live_enrichment": enrichment,
            "va_discrepancies": staging["va_discrepancies"],
            "rules_evaluation": staging["rules_evaluation"],
        }

    def refresh_va_discrepancies(self) -> list[dict[str, str]]:
        """Re-evaluate spoken intake facts against previously fetched Federal VA enrichment."""
        state = self._load_state()
        staging = state["intake_staging"]
        enrichment = staging.get("va_live_enrichment")
        if not isinstance(enrichment, dict):
            return []
        discrepancies = self._compute_va_discrepancies(staging, enrichment)
        staging["va_discrepancies"] = discrepancies
        self._apply_va_discrepancies_to_captured_facts(staging)
        self._save_state(state)
        return discrepancies

    def _apply_va_discrepancies_to_captured_facts(self, staging: dict[str, Any]) -> None:
        """Highlight mismatched Key Facts Extracted Live cards in-place with warning/error tones."""
        captured: dict[str, dict[str, str]] = staging.setdefault("captured_facts", {})
        discrepancies = staging.get("va_discrepancies") or []
        by_field = {str(d.get("field") or ""): d for d in discrepancies}

        if "Title 38 Veteran Status" in by_field and "veteran_name" in captured:
            d = by_field["Title 38 Veteran Status"]
            captured["veteran_name"]["tone"] = "error"
            captured["veteran_name"]["detail"] = f"Federal VA returned {d.get('va_record')} — verify DD-214 before submit"

        if "Branch of Service" in by_field and "military_service" in captured:
            d = by_field["Branch of Service"]
            captured["military_service"]["tone"] = "warning"
            captured["military_service"]["detail"] = (
                f"Federal VA shows {d.get('va_record')} (spoken: {d.get('spoken')}) — verify DD-214 before submit"
            )

        if "VA Disability Rating" in by_field and "benefits_va" in captured:
            d = by_field["VA Disability Rating"]
            captured["benefits_va"]["tone"] = "warning"
            captured["benefits_va"]["detail"] = (
                f"Spoken {d.get('spoken')} vs Federal VA {d.get('va_record')} — verify VA Award Letter (≥70% needed for $0 fee)"
            )

        if (
            "Active Medications (VA FHIR)" in by_field or "Clinical Diagnoses (VA FHIR)" in by_field
        ) and "meds_allergies" in captured:
            d = by_field.get("Active Medications (VA FHIR)") or by_field.get("Clinical Diagnoses (VA FHIR)") or {}
            captured["meds_allergies"]["tone"] = "warning"
            captured["meds_allergies"]["detail"] = f"Federal VA FHIR: {d.get('va_record')} — review before submit"

    def _compute_va_discrepancies(
        self, staging: dict[str, Any], enrichment: dict[str, Any]
    ) -> list[dict[str, str]]:
        """Compare spoken intake turns against empirical Federal VA API records and flag mismatches."""
        discrepancies: list[dict[str, str]] = []
        turns = staging.get("conversation_turns") or []
        spoken_all = " ".join(
            str(t.get("spoken_text") or "")
            for t in turns
            if t.get("speaker") not in ("staff", "nurse", "assistant", "guide")
        )
        spoken_low = spoken_all.lower()

        # 1. Title 38 Veteran Confirmation check
        conf_status = str(enrichment.get("confirmation_status") or "").upper()
        if conf_status and conf_status not in ("CONFIRMED", "UNAVAILABLE"):
            discrepancies.append(
                {
                    "field": "Title 38 Veteran Status",
                    "severity": "error",
                    "spoken": str(enrichment.get("applicant_name") or staging.get("full_name") or "Applicant"),
                    "va_record": conf_status,
                    "message": (
                        f"Federal VA Veteran Confirmation returned '{conf_status}'. "
                        "Verify exact legal name, date of birth, and DD-214 before submitting."
                    ),
                }
            )

        # 2. VA Disability Rating mismatch (critical for 38 CFR § 51.41 70%+ $0 fee exemption)
        va_rating = enrichment.get("combined_disability_rating")
        spoken_rating_matches = re.findall(r"\b(\d{1,3})\s*(?:%|percent\b)", spoken_low)
        if va_rating is not None and spoken_rating_matches:
            spoken_pct = int(spoken_rating_matches[-1])
            if 0 <= spoken_pct <= 100 and spoken_pct != int(va_rating):
                discrepancies.append(
                    {
                        "field": "VA Disability Rating",
                        "severity": "warning",
                        "spoken": f"{spoken_pct}%",
                        "va_record": f"{va_rating}%",
                        "message": (
                            f"Spoken VA disability rating ({spoken_pct}%) does not match the Federal VA record ({va_rating}%). "
                            "Because 38 CFR § 51.41 requires ≥70% for the $0 monthly maintenance exemption, please verify the VA Award Letter before submitting."
                        ),
                    }
                )

        # 3. Military Service Branch mismatch
        hist = enrichment.get("service_history") or {}
        va_branch = str(hist.get("branch") or "").strip()
        if va_branch:
            branch_keywords = {
                "army": ("army",),
                "navy": ("navy",),
                "air force": ("air force", "usaf"),
                "marine corps": ("marine", "marines", "usmc"),
                "coast guard": ("coast guard", "uscg"),
                "space force": ("space force",),
            }
            va_branch_norm = next(
                (b for b, kws in branch_keywords.items() if any(k in va_branch.lower() for k in kws)),
                "",
            )
            spoken_branches = [
                b for b, kws in branch_keywords.items() if any(re.search(rf"\b{re.escape(k)}\b", spoken_low) for k in kws)
            ]
            if va_branch_norm and spoken_branches and va_branch_norm not in spoken_branches:
                discrepancies.append(
                    {
                        "field": "Branch of Service",
                        "severity": "warning",
                        "spoken": ", ".join(b.title() for b in spoken_branches),
                        "va_record": va_branch,
                        "message": (
                            f"Spoken service branch ({', '.join(b.title() for b in spoken_branches)}) differs from Federal VA Service History ({va_branch}). "
                            "Please confirm against the DD-214 before submitting."
                        ),
                    }
                )

        # 4. Clinical FHIR check — user said "no medications" or "no health conditions" while VA FHIR lists active ones
        fhir = enrichment.get("clinical_fhir") or {}
        active_meds = fhir.get("active_medications") or []
        active_conds = fhir.get("active_conditions") or []
        if active_meds and re.search(r"\b(no|not\s+taking\s+any|none)\s+(?:current\s+)?med(?:ication)?s?\b", spoken_low):
            discrepancies.append(
                {
                    "field": "Active Medications (VA FHIR)",
                    "severity": "warning",
                    "spoken": "No medications reported",
                    "va_record": f"{len(active_meds)} active VA medications ({', '.join(active_meds[:3])})",
                    "message": (
                        "Spoken intake indicated no medications, but the Federal VA health record lists active prescriptions "
                        f"({', '.join(active_meds[:3])}). Please reconcile the medication list before submitting."
                    ),
                }
            )
        if active_conds and re.search(r"\b(no|none)\s+(?:medical\s+|health\s+)?(?:conditions|diagnoses|problems)\b", spoken_low):
            discrepancies.append(
                {
                    "field": "Clinical Diagnoses (VA FHIR)",
                    "severity": "warning",
                    "spoken": "No conditions reported",
                    "va_record": f"{len(active_conds)} active VA conditions ({', '.join(active_conds[:3])})",
                    "message": (
                        "Spoken intake indicated no medical conditions, but the Federal VA health record lists active diagnoses "
                        f"({', '.join(active_conds[:3])}). Please review before submitting."
                    ),
                }
            )

        return discrepancies

    def _resolve_upload_slot(self, doc_category: str, detected_type: str, filename: str) -> str:
        cat = (doc_category or detected_type or filename or "").strip().lower()
        if "dd214" in cat or "dd-214" in cat or "discharge_cert" in cat:
            return "dd214"
        if "polst" in cat:
            return "polst"
        if "poa" in cat or "directive" in cat or "will" in cat or "guardian" in cat:
            return "poa_directives"
        if "financial" in cat or "benefit" in cat or "medicare" in cat or "insurance" in cat or "tax" in cat:
            return "financial_insurance"
        if "immun" in cat or "vaccin" in cat or "mantoux" in cat or "tb_" in cat or cat == "tb":
            return "immunizations_tb"
        if "dependent" in cat or "marriage" in cat or "death" in cat or "gold_star" in cat or "goldstar" in cat:
            return "dependent_proof"
        if "497" in cat or "il497" in cat:
            return "il497_app"
        if "hp" in cat or "90d" in cat or "90-day" in cat or "90day" in cat or "note" in cat or "clinical" in cat:
            return "hp_90d"
        return "other"

    def _recompute_doc_flags_from_media(self, staging: dict[str, Any]) -> None:
        """Recompute required_docs flags strictly from currently uploaded files."""
        form26 = staging.setdefault("idva_form_2026", {})
        media = staging.get("uploaded_media") or []
        flags = {
            "dd214": False,
            "hp_90d": False,
            "poa_directives": False,
            "financial_insurance": False,
            "immunizations_tb": False,
            "dependent_proof": False,
        }
        for item in media:
            sk = self._resolve_upload_slot(
                str(item.get("slot_key") or ""),
                str(item.get("document_type") or ""),
                str(item.get("filename") or ""),
            )
            if sk == "dd214":
                flags["dd214"] = True
            elif sk == "hp_90d":
                flags["hp_90d"] = True
                if "vaccinations" in (item.get("fields_updated") or []) or "tb" in str(item.get("meta") or "").lower():
                    flags["immunizations_tb"] = True
            elif sk in ("poa_directives", "polst"):
                flags["poa_directives"] = True
            elif sk == "financial_insurance":
                flags["financial_insurance"] = True
            elif sk == "immunizations_tb":
                flags["immunizations_tb"] = True
            elif sk == "dependent_proof":
                flags["dependent_proof"] = True
            elif sk == "il497_app":
                # Official application summary covers demographics & form check
                pass
            else:
                flags["hp_90d"] = True

        form26["required_docs"] = flags
        milestones = set(staging.setdefault("milestones_completed", []))
        if all(flags[k] for k in ("dd214", "hp_90d", "poa_directives")):
            milestones.add("packet_docs")
        else:
            milestones.discard("packet_docs")
        staging["milestones_completed"] = sorted(milestones)

    def add_intake_media(
        self,
        filename: str,
        media_type: str,
        meta_summary: str,
        file_bytes: bytes | None = None,
        mime_type: str = "application/pdf",
        doc_category: str = "",
        replace_media_id: str = "",
    ) -> dict[str, Any]:
        """Parse an uploaded intake document (MedGemma 2 in LIVE mode + real PDF/text extraction) and hydrate intake staging."""
        from app.services.intake_document_extractor import extract_intake_fields_from_document

        state = self._load_state()
        staging = state["intake_staging"]
        extracted_summary = meta_summary
        ai_extraction: dict[str, Any] | None = None
        is_polst_name = "polst" in (doc_category or "").lower() or "polst" in (filename or "").lower()

        if self.settings.demo_mode.upper() == "LIVE" and file_bytes and not is_polst_name:
            try:
                med_out = MedGemmaService(self.settings).transcribe_medical_document(
                    document_bytes=file_bytes,
                    mime_type=mime_type,
                    filename=filename,
                )
                ai_extraction = med_out.get("extraction") or {}
            except Exception:
                ai_extraction = None

        doc_ext = extract_intake_fields_from_document(
            file_bytes=file_bytes,
            filename=filename,
            mime_type=mime_type,
            doc_category=doc_category,
            ai_extraction=ai_extraction,
        )
        if file_bytes or ai_extraction:
            extracted_summary = doc_ext["document_summary"]

        slot_key = self._resolve_upload_slot(doc_category, doc_ext["document_type"], filename)
        slot_labels = {
            "dd214": "DD Form 214",
            "hp_90d": "H&P & 90-Day Clinical Notes",
            "poa_directives": "POA & Advance Directives",
            "financial_insurance": "Financial, VA Rating & Medicare",
            "immunizations_tb": "Immunizations & TB Screening",
            "dependent_proof": "Dependent / Gold Star Proof",
            "polst": "Illinois POLST Scan",
            "il497_app": "IDVA Form IL 497-0290",
            "other": "Supporting Clinical Record",
        }

        icon_map = {
            "photo": "photo_camera",
            "pdf": "description",
            "audio": "graphic_eq",
            "video": "videocam",
        }

        # Handle Replace / New Version cleanly!
        media_list: list[dict[str, Any]] = staging.setdefault("uploaded_media", [])
        prev_version = 0
        single_slots = {"dd214", "hp_90d", "poa_directives", "financial_insurance", "immunizations_tb", "dependent_proof", "polst"}
        replaced_idx = -1
        if replace_media_id:
            for idx, existing in enumerate(media_list):
                if existing.get("id") == replace_media_id:
                    replaced_idx = idx
                    slot_key = str(existing.get("slot_key") or slot_key)
                    break
        elif slot_key in single_slots:
            for idx, existing in enumerate(media_list):
                if existing.get("slot_key") == slot_key:
                    replaced_idx = idx
                    break

        if replaced_idx >= 0:
            old_item = media_list.pop(replaced_idx)
            prev_version = int(old_item.get("version") or 1)
            old_bin = self.upload_dir / f"{old_item.get('id', '')}.bin"
            if old_bin.exists():
                try:
                    old_bin.unlink()
                except OSError:
                    pass

        media_id = f"media-{uuid.uuid4().hex[:10]}"
        size_kb = max(round(len(file_bytes) / 1024.0, 1), 0.1) if file_bytes else 0.0
        now_lbl = datetime.now(_CHICAGO_TZ).strftime("%H:%M CST")

        # Save actual uploaded bytes so "View" opens the exact uploaded document!
        resolved_doc_url = ""
        if file_bytes:
            self.upload_dir.mkdir(parents=True, exist_ok=True)
            (self.upload_dir / f"{media_id}.bin").write_bytes(file_bytes)
            resolved_doc_url = f"/api/valorcare/intake/media/{media_id}/file"
        else:
            docs_dir = Path(__file__).resolve().parent.parent / "static" / "docs"
            if (docs_dir / filename).exists():
                resolved_doc_url = f"/static/docs/{filename}"
            elif slot_key == "dd214":
                resolved_doc_url = "/static/docs/DD-214_Honorable_Discharge.pdf"
            elif slot_key == "poa_directives":
                resolved_doc_url = "/static/docs/Healthcare_Financial_POA_LivingWill.pdf"
            elif slot_key == "polst":
                resolved_doc_url = "/static/docs/Illinois_POLST_Advance_Directive.pdf"
            elif slot_key == "financial_insurance":
                resolved_doc_url = "/static/docs/VA_Benefits_Rating_and_Medicare_Verification.pdf"
            elif slot_key == "il497_app":
                resolved_doc_url = "/static/docs/IDVA_2026_Admission_Application_IL497-0290.pdf"
            else:
                resolved_doc_url = "/static/docs/Recent_HP_and_90Day_Progress_Notes.pdf"

        # Hydrate intake_staging, idva_form_2026, rule_signals, milestones & intake_steps_done from real extracted data!
        form26 = staging.setdefault("idva_form_2026", {})
        signals = staging.setdefault("rule_signals", {})
        milestones = set(staging.setdefault("milestones_completed", []))
        steps_done = set(staging.setdefault("intake_steps_done", []))
        fields_updated: list[str] = []

        if doc_ext["veteran_name"]:
            staging["full_name"] = doc_ext["veteran_name"]
            steps_done.add("veteran_name")
            fields_updated.append("veteran_name")
        if doc_ext["dob"]:
            staging["dob"] = doc_ext["dob"]
            fields_updated.append("dob")
        if doc_ext["military_branch"] or doc_ext["service_era"]:
            svc_parts = [p for p in (doc_ext["military_branch"], doc_ext["service_era"]) if p]
            staging["service_era"] = " • ".join(svc_parts)
            steps_done.add("military_service")
            milestones.add("eligibility")
            fields_updated.append("military_service")
        if doc_ext["discharge_character"]:
            form26["discharge_type"] = f"{doc_ext['discharge_character']} (DD-214 Extracted)"
            fields_updated.append("discharge_type")
        if doc_ext["active_duty_verified"]:
            signals["active_duty_verified"] = True
            steps_done.add("military_service")
            milestones.add("eligibility")
        if doc_ext["wartime_priority"]:
            signals["wartime_priority"] = True
        if doc_ext["il_residency_verified"]:
            signals["il_residency_verified"] = True
            steps_done.add("il_residency")
            milestones.add("eligibility")
            if doc_ext["il_county"]:
                form26["il_residency_12mo"] = f"Confirmed — Continuous Illinois Resident ({doc_ext['il_county']})"
            fields_updated.append("il_residency")
        if doc_ext["poa_contact"]:
            staging["poa"] = doc_ext["poa_contact"]
            steps_done.add("poa_contact")
            milestones.add("family_care")
            fields_updated.append("poa_contact")
        if doc_ext["advance_directives"]:
            form26["advance_directives"] = doc_ext["advance_directives"]
            milestones.add("benefits_directives")
            fields_updated.append("advance_directives")
        if int(doc_ext["va_rating_pct"] or 0) > 0:
            pct = int(doc_ext["va_rating_pct"])
            signals["va_rating_pct"] = pct
            form26["va_claim_rating"] = f"VA Service-Connected Rating: {pct}%" + (
                " ($0/mo under 38 CFR § 51.41)" if pct >= 70 else ""
            )
            steps_done.add("benefits_va")
            milestones.add("benefits_directives")
            fields_updated.append("va_rating_pct")
        if doc_ext["medicare_ab_verified"]:
            signals["medicare_ab_verified"] = True
            form26["medicare_ab"] = "Medicare Part A & Part B Active (Verified from Document)"
            steps_done.add("benefits_va")
            milestones.add("benefits_directives")
            fields_updated.append("medicare_ab")
        if doc_ext["diagnoses"]:
            staging["diagnosis"] = doc_ext["diagnoses"]
            fields_updated.append("diagnosis")
        if doc_ext["allergies"]:
            allerg_list = list(doc_ext["allergies"])
            staging["live_allergies"] = allerg_list
            staging["allergies"] = ", ".join(allerg_list)
            steps_done.add("meds_allergies")
            milestones.add("health_adls")
            fields_updated.append("allergies")
        if doc_ext["medications"]:
            meds_list = list(doc_ext["medications"])
            staging["live_meds"] = meds_list
            staging["reconciled_meds"] = meds_list
            steps_done.add("meds_allergies")
            milestones.add("health_adls")
            fields_updated.append("medications")
        if doc_ext["mobility_diet"]:
            staging["mobility_diet"] = doc_ext["mobility_diet"]
            staging["live_mobility_summary"] = doc_ext["mobility_diet"]
            steps_done.add("mobility_safety")
            milestones.add("health_adls")
            fields_updated.append("mobility_diet")
        if doc_ext["recent_falls"]:
            form26["recent_falls"] = doc_ext["recent_falls"]
            staging["live_falls_summary"] = doc_ext["recent_falls"]
            steps_done.add("mobility_safety")
            milestones.add("health_adls")
            fields_updated.append("recent_falls")
        if doc_ext["vaccinations"]:
            form26["vaccinations"] = doc_ext["vaccinations"]
            milestones.add("health_adls")
            fields_updated.append("vaccinations")
        if doc_ext["selected_homes"]:
            staging["selected_homes"] = list(doc_ext["selected_homes"])
            staging["home_id"] = doc_ext["selected_homes"][0]
            steps_done.add("homes_confirm")
            fields_updated.append("selected_homes")

        if slot_key == "dd214":
            milestones.add("eligibility")
            signals["active_duty_verified"] = True
        elif slot_key in ("poa_directives", "polst", "financial_insurance"):
            milestones.add("benefits_directives")
            if slot_key == "financial_insurance":
                signals["medicare_ab_verified"] = True
        elif slot_key in ("hp_90d", "immunizations_tb"):
            milestones.add("health_adls")
        elif slot_key in ("dependent_proof", "il497_app"):
            milestones.add("eligibility")

        new_item = {
            "id": media_id,
            "filename": filename,
            "mime_type": mime_type or "application/pdf",
            "slot_key": slot_key,
            "slot_label": slot_labels.get(slot_key, "Supporting Record"),
            "version": prev_version + 1,
            "uploaded_at": now_lbl,
            "size_kb": size_kb,
            "icon": icon_map.get(media_type, "description"),
            "meta": extracted_summary,
            "status": "Replaced (v" + str(prev_version + 1) + ")" if prev_version else ("Verified" if fields_updated else "Uploaded"),
            "url": resolved_doc_url,
            "document_type": doc_ext["document_type"],
            "extracted_badges": doc_ext["extracted_badges"][:6],
            "fields_updated": fields_updated,
        }
        media_list.insert(0, new_item)

        staging["milestones_completed"] = sorted(milestones)
        staging["intake_steps_done"] = sorted(steps_done)
        self._recompute_doc_flags_from_media(staging)

        self._sync_captured_facts(
            staging,
            steps_done,
            doc_ext.get("raw_text", ""),
            is_scripted=False,
        )

        self._save_state(state)
        return {
            "item": new_item,
            "replaced": prev_version > 0,
            "uploaded_media": staging["uploaded_media"],
            "extracted": {
                "document_type": doc_ext["document_type"],
                "document_summary": doc_ext["document_summary"],
                "extracted_badges": doc_ext["extracted_badges"],
                "fields_updated": fields_updated,
                "polst_requires_visual_review": doc_ext["polst_requires_visual_review"],
            },
        }

    def delete_intake_media(self, media_id: str) -> dict[str, Any]:
        """Delete an uploaded intake document cleanly and recompute document checklists & facts."""
        state = self._load_state()
        staging = state["intake_staging"]
        media_list: list[dict[str, Any]] = staging.setdefault("uploaded_media", [])
        target_idx = next((i for i, m in enumerate(media_list) if m.get("id") == media_id), -1)
        if target_idx < 0:
            raise KeyError(f"Uploaded document '{media_id}' not found.")

        removed = media_list.pop(target_idx)
        cached_bin = self.upload_dir / f"{media_id}.bin"
        if cached_bin.exists():
            try:
                cached_bin.unlink()
            except OSError:
                pass

        self._recompute_doc_flags_from_media(staging)
        self._sync_captured_facts(
            staging,
            set(staging.get("intake_steps_done") or []),
            "",
            is_scripted=False,
        )
        self._save_state(state)
        return {
            "deleted": True,
            "removed": removed,
            "uploaded_media": staging["uploaded_media"],
        }

    def get_uploaded_media_file(self, media_id: str) -> tuple[bytes, str, str]:
        """Return (bytes, mime_type, filename) for a previously uploaded intake document."""
        state = self._load_state()
        media_list = (state.get("intake_staging") or {}).get("uploaded_media") or []
        item = next((m for m in media_list if m.get("id") == media_id), None)
        if item is None:
            raise KeyError(f"Uploaded document '{media_id}' not found.")
        cached_bin = self.upload_dir / f"{media_id}.bin"
        if not cached_bin.exists():
            raise FileNotFoundError(f"File payload for '{media_id}' is not stored on disk.")
        return (
            cached_bin.read_bytes(),
            str(item.get("mime_type") or "application/pdf"),
            str(item.get("filename") or f"{media_id}.pdf"),
        )

    def send_intake_interview_message(
        self,
        question: str,
        language: str = "es",
    ) -> dict[str, Any]:
        """Translate and log a bilingual intake interview turn."""
        state = self._load_state()
        q = question.strip()
        if not q:
            return {"thread": state["intake_staging"]["text_thread"]}

        translated = q
        family_reply_orig = ""
        family_reply_en = ""

        if self.settings.demo_mode.upper() == "LIVE" and language != "en":
            gem_out = EnterpriseGeminiService(self.settings).answer_general_query(
                question=f"Translate this clinical intake question to language '{language}': {q}",
                role="staff",
                language=language,
                portal_context={"resident": state["intake_staging"]["full_name"]},
            )
            translated = gem_out["reply"].get("translated_reply") or gem_out["reply"].get("answer_en") or q
        else:
            lang_prefix = {
                "es": f"[Español] {q} — ¿Puede confirmar las preferencias diarias y necesidades de apoyo?",
                "pl": f"[Polski] {q} — Czy mogą Państwo potwierdzić codzienne preferencje i potrzeby opieki?",
                "tl": f"[Tagalog] {q} — Maaari po bang kumpirmahin ang araw-araw na pangangailangan at kagustuhan?",
                "zh": f"[中文] {q} — 请确认日常护理偏好和支持需求？",
                "en": q,
            }
            translated = lang_prefix.get(language, q)
            family_map = {
                "es": (
                    "Prefiere desayunar temprano, necesita ayuda con las medias de compresión y escucha música tradicional.",
                    "Prefers an early breakfast, needs assistance with compression socks, and enjoys traditional music.",
                ),
                "pl": (
                    "Woli wczesne śniadanie, potrzebuje pomocy przy pończochach uciskowych i lubi muzykę klasyczną.",
                    "Prefers an early breakfast, needs assistance with compression socks, and enjoys classical music.",
                ),
                "tl": (
                    "Mas gusto niya ng maagang almusal, kailangan ng tulong sa medyas, at mahilig sa radyo.",
                    "Prefers an early breakfast, needs assistance with compression socks, and enjoys listening to radio.",
                ),
                "zh": (
                    "喜欢早点吃早餐，需要协助穿弹力袜，午后喜欢听轻音乐。",
                    "Prefers an early breakfast, needs assistance with compression socks, and enjoys soft afternoon music.",
                ),
                "en": (
                    "Prefers an early breakfast, needs assistance with compression socks, and enjoys listening to classical radio.",
                    "Prefers an early breakfast, needs assistance with compression socks, and enjoys listening to classical radio.",
                ),
            }
            family_reply_orig, family_reply_en = family_map.get(language, family_map["en"])

        state["intake_staging"]["text_thread"].append(
            {"sender": "RN M. Alvarez", "original": q, "translated": translated}
        )
        if family_reply_orig:
            state["intake_staging"]["text_thread"].append(
                {
                    "sender": f"{state['intake_staging']['poa'].split('•')[0].strip()}",
                    "original": family_reply_orig,
                    "translated": family_reply_en,
                }
            )
        self._save_state(state)
        return {"thread": state["intake_staging"]["text_thread"]}

    def submit_multi_home_applications(
        self,
        payload: dict[str, Any] | None = None,
        profile_id: str | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        """Automatically assemble & submit tailored official packets (IL 497-0290 & 497-0462) to every selected home."""
        state = self._load_state()
        staging = state["intake_staging"]
        body = payload or {}
        valid_ids = ("quincy", "lasalle", "manteno", "chicago", "anna")

        raw_homes = body.get("selected_homes")
        if isinstance(raw_homes, list) and raw_homes:
            selected_homes = []
            for h in raw_homes:
                hid = str(h).strip().lower()
                if hid in valid_ids and hid not in selected_homes:
                    selected_homes.append(hid)
        else:
            selected_homes = [
                str(h).strip().lower()
                for h in (staging.get("selected_homes") or [staging.get("home_id") or "quincy"])
                if str(h).strip().lower() in valid_ids
            ]

        if not selected_homes:
            return {"ok": False, "error": "Select at least one Illinois Veterans' Home before submitting."}

        applicant_type = str(body.get("applicant_type") or staging.get("applicant_type") or "veteran").strip().lower()
        care_level = str(body.get("care_level_code") or staging.get("care_level_code") or "skilled_nursing").strip().lower()
        if applicant_type not in APPLICANT_LABELS:
            applicant_type = "veteran"
        if care_level not in CARE_LEVEL_LABELS:
            care_level = "skilled_nursing"

        staging["selected_homes"] = selected_homes
        staging["home_id"] = selected_homes[0]
        staging["applicant_type"] = applicant_type
        staging["care_level_code"] = care_level

        form26 = staging.setdefault("idva_form_2026", {})
        form26["applicant_status"] = APPLICANT_LABELS[applicant_type]
        form26["care_level_applied"] = CARE_LEVEL_LABELS[care_level]
        signals = copy.deepcopy(staging.get("rule_signals") or {})
        signals["required_docs"] = form26.get("required_docs") or {}
        signals["milestones_completed"] = staging.get("milestones_completed") or []

        multi_eval = evaluate_multi_home_intake(
            selected_homes=selected_homes,
            applicant_type=applicant_type,
            care_level=care_level,
            signals=signals,
        )
        if not multi_eval["can_submit_all_selected"]:
            reasons = [
                f"{item['short_name']}: {item['reason']}"
                for item in multi_eval.get("ineligible_selected_homes", [])
            ]
            if signals.get("clinical_exclusions"):
                reasons.append("Statewide clinical scope exclusion flagged — coordinate VA Medical Center referral.")
            if signals.get("acdutra_only") and applicant_type == "veteran":
                reasons.append("Active duty service criterion not met (ACDUTRA only under 20 ILCS 2805/2.01).")
            return {
                "ok": False,
                "error": " • ".join(reasons) or "One or more selected homes do not match statutory eligibility.",
                "ineligible_homes": multi_eval.get("ineligible_selected_homes", []),
                "all_eligible_homes": multi_eval.get("all_eligible_homes", []),
            }

        full_name = str(body.get("full_name") or staging.get("full_name") or "Navarro, Hector R.").strip()
        service_era = str(body.get("service_era") or staging.get("service_era") or "U.S. Army • Vietnam Era").strip()
        dob = str(body.get("dob") or staging.get("dob") or "1948-06-14 (Age 78)").strip()
        poa = str(body.get("poa") or staging.get("poa") or "Elena Navarro (Daughter)").strip()
        diagnosis = str(body.get("diagnosis") or staging.get("diagnosis") or "Post-acute CHF, Type 2 DM").strip()
        allergies = str(body.get("allergies") or staging.get("allergies") or "Penicillin, Sulfa").strip()
        mobility_diet = str(body.get("mobility_diet") or staging.get("mobility_diet") or "1-Person Walker Assist").strip()
        language = str(body.get("language") or staging.get("language") or "es").strip()
        reconciled_meds = list(staging.get("reconciled_meds") or [])

        surname_slug = re.sub(r"[^a-z0-9]+", "", full_name.split(",")[0].lower()) or "applicant"
        applicant_key = surname_slug

        # Default wartime priority true for Vietnam/Korea/WWII/Gulf veterans if era indicates wartime conflict
        era_lower = service_era.lower()
        wartime = bool(signals.get("wartime_priority")) or any(
            w in era_lower for w in ("vietnam", "korea", "wwii", "gulf", "oef", "oif")
        )
        va_rating_pct = int(signals.get("va_rating_pct") or 40)
        priority = compute_priority_tier(applicant_type, wartime)
        fee_summary = estimate_monthly_fee_summary(va_rating_pct, care_level)

        req_docs = form26.get("required_docs") or {}
        docs_complete = all(bool(req_docs.get(k)) for k in ("dd214", "hp_90d", "poa_directives"))
        initial_stage = "ADJUTANT_REVIEW" if docs_complete else "PACKET_SUBMITTED"
        clock = state["shift_info"]["clock_display"]
        short_clock = clock.split(" ")[0]
        baselines = state.get("home_waitlist_baselines") or {}

        apps: list[dict[str, Any]] = state.setdefault("admissions_applications", [])
        # Replace any prior non-admitted drafts for this same applicant + home cleanly
        created_apps: list[dict[str, Any]] = []
        base_seq = 60 + len(apps)

        for idx, hid in enumerate(selected_homes):
            prof = get_home_profile(hid)
            b_home = baselines.get(hid) or {}
            adjutant_office = b_home.get(
                "adjutant_office", f"Office of the Adjutant — {prof['short_name']} • {prof['admissions_phone']}"
            )
            seq_num = base_seq + idx
            app_id = f"APP-{hid.upper()}-2027-{seq_num:03d}"
            pkt_id = f"PKT-{hid.upper()}-2027-{seq_num:03d}"

            # Avoid duplicating an existing active submission for the exact same applicant & home
            existing = next(
                (
                    a
                    for a in apps
                    if a.get("applicant_key") == applicant_key
                    and str(a.get("home_id")).lower() == hid
                    and a.get("stage") not in ("WITHDRAWN_ADMITTED_ELSEWHERE", "WITHDRAWN_BY_APPLICANT")
                ),
                None,
            )
            if existing is not None:
                app_id = existing["id"]
                pkt_id = existing["packet_id"]

            home_checklist = build_home_packet_requirements(
                home_id=hid,
                applicant_type=applicant_type,
                care_level=care_level,
                uploaded_media=staging.get("uploaded_media") or [],
                req_docs=req_docs,
                signals=signals,
                form_details=form26,
            )

            attachments: list[dict[str, Any]] = []
            seen_filenames: set[str] = set()
            for req_it in home_checklist["required_documents"]:
                uf = req_it.get("uploaded_file")
                fname = (uf or {}).get("filename") or "Pending Upload"
                attachments.append(
                    {
                        "label": req_it["title"],
                        "slot_key": req_it["upload_slot"],
                        "statute": req_it["statute"],
                        "filename": fname,
                        "url": (uf or {}).get("url") or "",
                        "version": (uf or {}).get("version") or 1,
                        "verified": bool(req_it["verified"]),
                    }
                )
                if uf and uf.get("filename"):
                    seen_filenames.add(str(uf["filename"]))
            # Append any extra uploaded files (e.g. POLST scan, IL 497-0290, Chest X-Ray)
            for up in staging.get("uploaded_media") or []:
                fname = str(up.get("filename") or "")
                if fname and fname not in seen_filenames:
                    attachments.append(
                        {
                            "label": str(up.get("slot_label") or "Uploaded Intake Document"),
                            "slot_key": str(up.get("slot_key") or "other"),
                            "filename": fname,
                            "url": str(up.get("url") or ""),
                            "version": int(up.get("version") or 1),
                            "verified": True,
                        }
                    )
                    seen_filenames.add(fname)

            home_forms = [
                f"{f['code']} — {f['title']}" for f in home_checklist["state_and_va_forms"]
            ]

            packet_record = {
                "id": app_id,
                "packet_id": pkt_id,
                "applicant_key": applicant_key,
                "applicant_name": full_name,
                "applicant_type": applicant_type,
                "applicant_label": APPLICANT_LABELS[applicant_type],
                "service_era": service_era,
                "dob": dob,
                "poa": poa,
                "language": language,
                "diagnosis": diagnosis,
                "allergies": allergies,
                "reconciled_meds": reconciled_meds,
                "mobility_diet": mobility_diet,
                "va_rating_pct": va_rating_pct,
                "wartime_priority": wartime,
                "home_id": hid,
                "home_name": prof["full_name"],
                "home_short_name": prof["short_name"],
                "adjutant_office": adjutant_office,
                "care_level_code": care_level,
                "care_level_label": CARE_LEVEL_LABELS[care_level],
                "stage": initial_stage,
                "queue_rank": 99,
                "priority_tier": priority["tier"],
                "priority_short_label": priority["short_label"],
                "priority_label": priority["label"],
                "priority_statute": priority["statute"],
                "statutory_pathway": get_statutory_pathway(hid),
                "estimated_monthly_fee": fee_summary,
                "completeness_passed": home_checklist["completeness_ready"],
                "isp_background_status": "Pending — Initiated Upon ARC Approval (210 ILCS 45/2-201.5)",
                "clinical_refresh_status": "Current (<60 days)" if req_docs.get("hp_90d") else "Awaiting Recent H&P (<60d)",
                "forms": home_forms,
                "attachments": attachments,
                "state_packet_checklist": home_checklist,
                "signoffs": {
                    "applicant_rep": f"Signed — {poa.split('•')[0].strip()}",
                    "adjutant": "In Review — Completeness Gate Passed" if docs_complete else "Pending Completeness Gate",
                    "medical_officer": "Pending Adjutant Clearance",
                    "administrator": "Pending",
                },
                "form_details": {
                    "il_residency_12mo": form26.get("il_residency_12mo", "Confirmed — Illinois Resident ≥12 months"),
                    "discharge_type": form26.get("discharge_type", "Honorable (DD-214)"),
                    "medicare_ab": form26.get("medicare_ab", "Medicare Part A & Part B Active"),
                    "va_claim_rating": form26.get("va_claim_rating", f"VA Service-Connected Rating: {va_rating_pct}%"),
                    "advance_directives": form26.get("advance_directives", f"POA: {poa}"),
                    "vaccinations": form26.get("vaccinations", "TB/Mantoux Negative • Pneumovax & Influenza Current"),
                    "behavioral_screen": form26.get("behavioral_screen", "No elopement or combative history"),
                    "adls_summary": form26.get("adls_summary", "Partial ADL assist; communicates clearly"),
                    "dme_equipment": form26.get("dme_equipment", "Rolling Walker"),
                    "recent_falls": form26.get("recent_falls", "Fall precaution documented"),
                },
                "submitted_at": f"2027-01-13 {clock}",
                "updated_at": f"2027-01-13 {clock}",
                "timeline": [
                    {
                        "time": f"Jan 13 • {short_clock}",
                        "label": (
                            f"Official Packet ({pkt_id}) Auto-Generated & Submitted to {prof['short_name']} Adjutant"
                        ),
                    },
                    {
                        "time": f"Jan 13 • {short_clock}",
                        "label": (
                            "Completeness Gate Passed (All 3 Pre-Review Docs Attached) — Routed to Adjutant Review"
                            if docs_complete
                            else "Queued at Completeness Gate — Attach remaining pre-review docs or advance to Adjutant"
                        ),
                    },
                ],
            }

            if existing is not None:
                existing.update(packet_record)
                created_apps.append(existing)
            else:
                apps.insert(0, packet_record)
                created_apps.append(packet_record)

        home_names_list = ", ".join(get_home_profile(h)["short_name"].replace(" Home", "") for h in selected_homes)
        staging["submitted_multi_home"] = True
        staging["submitted_application_ids"] = [a["id"] for a in created_apps]
        record_guest_applications(
            state,
            [a["id"] for a in created_apps],
            profile_id=profile_id,
            session_id=session_id,
        )
        state["operational_feed"].insert(
            0,
            {
                "id": f"feed-multi-{len(state['operational_feed']) + 1}",
                "home_tag": f"MULTI-HOME INTAKE • {len(created_apps)} HOMES",
                "tone": "success",
                "message": (
                    f"{full_name}: {len(created_apps)} official packets (IL 497-0290 & IL 497-0462) automatically "
                    f"generated and dispatched to {home_names_list}."
                ),
            },
        )
        self._recompute_waitlists(state)
        self._save_state(state)
        return {
            "ok": True,
            "submitted_count": len(created_apps),
            "applicant_key": applicant_key,
            "applications": created_apps,
        }

    def advance_application_stage(
        self,
        application_id: str,
        action: str,
        note: str = "",
    ) -> dict[str, Any]:
        """Advance an Illinois Veterans' Home admission application through the official IDVA workflow."""
        state = self._load_state()
        apps: list[dict[str, Any]] = state.setdefault("admissions_applications", [])
        app_rec = next((a for a in apps if a.get("id") == application_id), None)
        if app_rec is None:
            raise KeyError(f"Unknown admission application '{application_id}'")

        act = action.strip().lower()
        clock = state["shift_info"]["clock_display"]
        short_clock = clock.split(" ")[0]
        home_short = app_rec.get("home_short_name", "Home")
        note_suffix = f" ({note.strip()})" if note.strip() else ""
        admitted_resident: dict[str, Any] | None = None
        auto_withdrawn_ids: list[str] = []

        if act == "start_adjutant":
            app_rec["stage"] = "ADJUTANT_REVIEW"
            app_rec["completeness_passed"] = True
            for att in app_rec.get("attachments", []):
                att["verified"] = True
            app_rec["signoffs"]["adjutant"] = "In Review — Verifying Service & IL Residency"
            app_rec["timeline"].append(
                {
                    "time": f"Jan 13 • {short_clock}",
                    "label": f"Completeness Gate Cleared — Routed to {home_short} Office of the Adjutant{note_suffix}",
                }
            )
        elif act == "approve_adjutant":
            app_rec["stage"] = "ARC_CLINICAL_REVIEW"
            app_rec["completeness_passed"] = True
            app_rec["signoffs"]["adjutant"] = "Verified — 20 ILCS 2805/2.01 & 5-Yr Asset Rule Met"
            app_rec["signoffs"]["medical_officer"] = "In Review — ARC Clinical & PASRR Panel"
            app_rec["timeline"].append(
                {
                    "time": f"Jan 13 • {short_clock}",
                    "label": f"Adjutant Approved Legal/Military Eligibility — Sent to ARC Clinical Review{note_suffix}",
                }
            )
        elif act == "approve_arc_waitlist":
            app_rec["stage"] = "WAITLISTED"
            # Assign next chronological queue_rank inside this home + care pool
            same_pool_ranks = [
                int(a.get("queue_rank", 0))
                for a in apps
                if a.get("stage") == "WAITLISTED"
                and a.get("home_id") == app_rec.get("home_id")
                and a.get("care_level_code") == app_rec.get("care_level_code")
                and a.get("id") != app_rec.get("id")
                and int(a.get("queue_rank", 99)) < 99
            ]
            app_rec["queue_rank"] = (max(same_pool_ranks) + 1) if same_pool_ranks else 1
            app_rec["isp_background_status"] = "Cleared — ISP UCIA & Identified Offender Check"
            app_rec["signoffs"]["adjutant"] = app_rec["signoffs"].get("adjutant", "Verified")
            app_rec["signoffs"]["medical_officer"] = f"Medically Eligible — {app_rec.get('care_level_label', 'Skilled Nursing')}"
            app_rec["signoffs"]["administrator"] = "Approved — Placed on Chronological Priority Waitlist"
            app_rec["timeline"].append(
                {
                    "time": f"Jan 13 • {short_clock}",
                    "label": (
                        f"ARC Approved & ISP Background Cleared — Placed on {home_short} Waitlist "
                        f"({app_rec.get('priority_short_label', 'Priority')}){note_suffix}"
                    ),
                }
            )
            state["operational_feed"].insert(
                0,
                {
                    "id": f"feed-wl-{len(state['operational_feed']) + 1}",
                    "home_tag": f"{str(app_rec['home_id']).upper()} • WAITLISTED",
                    "tone": "secondary",
                    "message": (
                        f"{app_rec['applicant_name']} approved by ARC & ISP background check at {home_short}; "
                        f"written notice sent & placed on chronological waitlist."
                    ),
                },
            )
        elif act == "offer_bed":
            app_rec["stage"] = "BED_OFFERED"
            app_rec["isp_background_status"] = "Cleared — ISP UCIA & Identified Offender Check"
            app_rec["clinical_refresh_status"] = "60-Day H&P & 90-Day Notes Refreshed ✓"
            app_rec["signoffs"]["medical_officer"] = f"Medically Eligible — {app_rec.get('care_level_label', 'Skilled Nursing')}"
            app_rec["signoffs"]["administrator"] = f"Bed Offer Extended — {home_short} (48h Response Window)"
            app_rec["timeline"].append(
                {
                    "time": f"Jan 13 • {short_clock}",
                    "label": f"Bed Offer Extended at {home_short} — 60-Day H&P Refreshed & Part 108 Fee Ready{note_suffix}",
                }
            )
            state["operational_feed"].insert(
                0,
                {
                    "id": f"feed-offer-{len(state['operational_feed']) + 1}",
                    "home_tag": f"{str(app_rec['home_id']).upper()} • BED OFFER",
                    "tone": "tertiary",
                    "message": (
                        f"Bed offer extended to {app_rec['applicant_name']} at {home_short} "
                        f"({app_rec.get('care_level_label', 'Skilled Nursing')}); family notified."
                    ),
                },
            )
        elif act == "complete_admission":
            app_rec["stage"] = "ADMITTED"
            app_rec["isp_background_status"] = "Cleared — ISP UCIA & Identified Offender Check"
            app_rec["clinical_refresh_status"] = "Admission Exam & Resident Contract Executed (§ 340.1420)"
            app_rec["signoffs"]["administrator"] = "Admitted — Resident Contract & VA 10-10EZ/10-10SH Filed"
            app_rec["timeline"].append(
                {
                    "time": f"Jan 13 • {short_clock}",
                    "label": f"Admitted to {home_short} — Floor Chart, eMAR & Shift Handoff Activated{note_suffix}",
                }
            )
            # Create live resident chart across Census, Shift Handoff, eMAR, and Rounding!
            admitted_resident = self._create_or_update_resident_from_application(state, app_rec)

            # Automatically close sibling applications at other homes so waitlist slots open up!
            for sibling in apps:
                if (
                    sibling.get("applicant_key") == app_rec.get("applicant_key")
                    and sibling.get("id") != app_rec.get("id")
                    and sibling.get("stage")
                    not in ("ADMITTED", "WITHDRAWN_ADMITTED_ELSEWHERE", "WITHDRAWN_BY_APPLICANT")
                ):
                    sibling["stage"] = "WITHDRAWN_ADMITTED_ELSEWHERE"
                    sibling["updated_at"] = f"2027-01-13 {clock}"
                    sibling["timeline"].append(
                        {
                            "time": f"Jan 13 • {short_clock}",
                            "label": f"Closed Automatically — Applicant Admitted at {home_short} (Waitlist Slot Released)",
                        }
                    )
                    auto_withdrawn_ids.append(sibling["id"])

            if app_rec.get("applicant_key") == "navarro":
                state["intake_staging"]["admitted"] = True
                state["intake_staging"]["admitted_at"] = clock
                state["intake_staging"]["home_id"] = app_rec["home_id"]
        elif act == "decline_offer":
            app_rec["stage"] = "WAITLISTED"
            app_rec["signoffs"]["administrator"] = "Bed Offer Declined / Deferred — Preserving Sibling Home Waitlists"
            app_rec["timeline"].append(
                {
                    "time": f"Jan 13 • {short_clock}",
                    "label": f"Bed Offer Declined at {home_short} — Returned to Waitlist Without Affecting Other Homes{note_suffix}",
                }
            )
            state["operational_feed"].insert(
                0,
                {
                    "id": f"feed-decline-{len(state['operational_feed']) + 1}",
                    "home_tag": f"{str(app_rec['home_id']).upper()} • OFFER DECLINED",
                    "tone": "secondary",
                    "message": (
                        f"{app_rec['applicant_name']} deferred the bed offer at {home_short}; "
                        f"slot released to next veteran in line while sibling home waitlists remain active."
                    ),
                },
            )
        elif act == "withdraw":
            app_rec["stage"] = "WITHDRAWN_BY_APPLICANT"
            app_rec["timeline"].append(
                {
                    "time": f"Jan 13 • {short_clock}",
                    "label": f"Application Withdrawn by Veteran / Family{note_suffix}",
                }
            )
        else:
            raise ValueError(f"Unsupported admission action '{action}'")

        app_rec["updated_at"] = f"2027-01-13 {clock}"
        self._recompute_waitlists(state)
        self._save_state(state)
        return {
            "ok": True,
            "application": app_rec,
            "admitted_resident": admitted_resident,
            "auto_withdrawn_ids": auto_withdrawn_ids,
        }

    def _create_or_update_resident_from_application(
        self,
        state: dict[str, Any],
        app_rec: dict[str, Any],
    ) -> dict[str, Any]:
        """Materialize an admitted application directly onto the active nursing home floor."""
        home_id = str(app_rec.get("home_id") or "quincy").lower()
        target_h = next((h for h in state["homes"] if h["id"] == home_id), state["homes"][0])
        wing_bed = self._select_matching_wing_bed(
            target_h, str(app_rec.get("care_level_code") or "skilled_nursing")
        )
        room_match = re.search(r"(?:Rm|Apt)\s+([A-Za-z0-9-]+)", wing_bed)
        room_code = room_match.group(1) if room_match else "218-B"
        wing_parts = wing_bed.split("•")
        wing_name = wing_parts[1].split("—")[0].strip() if len(wing_parts) > 1 else target_h.get("default_wing", "Main Wing")

        full_name = str(app_rec.get("applicant_name") or "Veteran").strip()
        service_era = str(app_rec.get("service_era") or "U.S. Armed Forces").strip()
        branch = service_era.split("•")[0].strip() if "•" in service_era else "US Army"
        dob = str(app_rec.get("dob") or "1948-06-14 (Age 78)")
        age_match = re.search(r"Age\s+(\d+)", dob)
        age_val = int(age_match.group(1)) if age_match else 78
        dob_clean = dob.split("(")[0].strip()
        allergies = str(app_rec.get("allergies") or "NKDA")
        diagnosis = str(app_rec.get("diagnosis") or "Skilled Nursing Admission")
        poa = str(app_rec.get("poa") or "Authorized Representative")
        res_id = str(app_rec.get("applicant_key") or "navarro")
        clock = state["shift_info"]["clock_display"].split(" ")[0]

        med_list = app_rec.get("reconciled_meds") or ["Lisinopril 10 mg PO Daily", "Furosemide 20 mg PO Daily"]
        medications = [
            {
                "id": f"med-{res_id}-{idx + 1}",
                "name": m_str.split(" PO")[0].strip(),
                "schedule": f"1 Dose • Due 08:00 ({app_rec.get('packet_id', 'Admission Order')})",
                "kind": "scheduled",
                "status": "due",
                "status_text": "Due Now",
                "hold_banner": "Verify baseline vitals prior to first admission dose." if idx == 0 else "",
                "note": f"Reconciled from {app_rec.get('packet_id', 'IDVA Packet')}.",
            }
            for idx, m_str in enumerate(med_list[:3])
        ]

        new_resident = {
            "id": res_id,
            "home_id": home_id,
            "name": full_name,
            "preferred_name": full_name.split(",")[-1].strip().split(" ")[0] if "," in full_name else full_name,
            "room": room_code,
            "branch": branch,
            "service_era": service_era,
            "age": age_val,
            "dob": dob_clean,
            "wing": wing_name,
            "primary_dx": diagnosis,
            "code_status": "Full Code",
            "allergy": allergies,
            "allergy_tone": "error" if allergies and allergies.upper() != "NKDA" else "success",
            "precautions": [
                {"label": "New Admission", "tone": "tertiary", "icon": "person_add"},
                {"label": allergies.split(",")[0].strip(), "tone": "error" if allergies.upper() != "NKDA" else "surface", "icon": ""},
            ],
            "acuity_badges": [
                {"label": "New Admission", "tone": "tertiary", "icon": "person_add"},
                {"label": app_rec.get("care_level_label", "Skilled Nursing"), "tone": "secondary", "icon": ""},
            ],
            "tags": ["new", "meds", "acuity"],
            "primary_nurse": target_h.get("charge_nurse", state["shift_info"]["charge_nurse"]),
            "poa": poa,
            "poa_lang": app_rec.get("language", "en"),
            "mobility_diet": app_rec.get("mobility_diet", "1-Person Assist • Regular"),
            "swallow_note": "Regular Liquids • Whole Tablets OK",
            "status_label": f"Admitted {clock}",
            "status_tone": "success",
            "next_action_label": "Open eMAR",
            "next_action_screen": "emar",
            "vitals": {
                "bp": "132/78",
                "hr": "74 bpm",
                "spo2": "97%",
                "temp": "98.4°F",
                "pain": "1 / 10",
                "recorded_at": clock,
                "pre_med_status": "Admission Safe",
                "pre_med_tone": "success",
            },
            "sbar": {
                "reviewed": False,
                "unread_label": "New Admission SBAR",
                "s": f"Admitted from {app_rec.get('packet_id', 'IDVA Admissions Queue')} ({diagnosis}). Resident contract executed (§ 340.1420).",
                "b": f"{service_era}; Allergies: {allergies}. {app_rec.get('estimated_monthly_fee', '')}",
                "a": "Baseline admission vitals stable (BP 132/78, HR 74, SpO2 97%); orientation completed with family.",
                "r": "Initiate floor care plan, complete admission physical exam within 72h (§ 340.1500), and verify 08:00 eMAR.",
                "dictation_sample": f"{full_name} settled into room {room_code}, baseline vitals stable, family oriented to wing care team.",
                "provider_notified": "",
                "provider_notified_time": "",
                "has_emar_conflict": False,
            },
            "medications": medications,
            "rounding": {
                "in_queue": True,
                "priority": 2,
                "badge_text": "Admission Check",
                "badge_tone": "warning",
                "summary": f"New Admission • Room {room_code} orientation, skin check & initial vitals",
                "assist_badge": app_rec.get("care_level_label", "Skilled Nursing"),
                "next_turn_time": "09:45",
                "chips": [
                    {"label": "Sacral Skin Intact", "active": True},
                    {"label": "Call Light in Reach", "active": True},
                    {"label": "Bed Low & Locked", "active": False},
                    {"label": "Fluid Intake +240 mL", "active": False},
                ],
                "dictation_sample": f"{full_name} oriented to room {room_code}, BP 130/76, HR 72 bpm, SpO2 97%, pain 0/10, bed low and locked.",
            },
        }

        existing_idx = next((i for i, r in enumerate(state["residents"]) if r["id"] == res_id), None)
        if existing_idx is None:
            state["residents"].insert(1, new_resident)
            target_h["occupied"] = int(target_h["occupied"]) + 1
            target_h["beds_open"] = max(int(target_h["beds_open"]) - 1, 0)
            target_h["high_acuity_count"] = int(target_h["high_acuity_count"]) + 1
            state["operational_feed"].insert(
                0,
                {
                    "id": f"feed-admit-q-{len(state['operational_feed']) + 1}",
                    "home_tag": f"{home_id.upper()} • ADMITTED TO FLOOR",
                    "tone": "success",
                    "message": (
                        f"{full_name} admitted from {app_rec.get('packet_id')} to {wing_name} Rm {room_code}; "
                        f"Census, Shift Handoff, eMAR & sibling home waitlists updated automatically."
                    ),
                },
            )
        else:
            state["residents"][existing_idx] = new_resident
        return new_resident

    def admit_veteran(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Admit incoming veteran -> creates live Census, Shift Handoff, eMAR, Rounding & Executive records."""
        state = self._load_state()
        staging = state["intake_staging"]

        home_id = str(payload.get("home_id") or staging["home_id"]).lower()
        full_name = str(payload.get("full_name") or staging["full_name"]).strip()
        service_era = str(payload.get("service_era") or staging["service_era"]).strip()
        wing_bed = str(payload.get("wing_bed") or staging["wing_bed"]).strip()
        poa = str(payload.get("poa") or staging["poa"]).strip()
        dob = str(payload.get("dob") or staging["dob"]).strip()
        diagnosis = str(payload.get("diagnosis") or staging["diagnosis"]).strip()
        allergies = str(payload.get("allergies") or staging["allergies"]).strip()
        care_level = str(payload.get("care_level") or staging["care_level"]).strip()
        language = str(payload.get("language") or staging["language"]).strip()

        # Parse wing & room from wing_bed string (e.g. "Quincy • Oak Ridge Wing — Rm 218-B")
        room_match = re.search(r"Rm\s+([A-Za-z0-9-]+)", wing_bed)
        room_code = room_match.group(1) if room_match else "218-B"
        wing_parts = wing_bed.split("•")
        wing_name = wing_parts[1].split("—")[0].strip() if len(wing_parts) > 1 else "Oak Ridge Wing"
        branch = service_era.split("•")[0].strip() if "•" in service_era else "US Army"
        code_status = care_level.split("•")[0].strip() if "•" in care_level else "Full Code"

        age_match = re.search(r"Age\s+(\d+)", dob)
        age_val = int(age_match.group(1)) if age_match else 78
        dob_clean = dob.split("(")[0].strip()

        res_id = "navarro"
        new_resident = {
            "id": res_id,
            "home_id": home_id,
            "name": full_name,
            "preferred_name": full_name.split(",")[-1].strip().split(" ")[0] if "," in full_name else full_name,
            "room": room_code,
            "branch": branch,
            "service_era": service_era,
            "age": age_val,
            "dob": dob_clean,
            "wing": wing_name,
            "primary_dx": diagnosis,
            "code_status": code_status,
            "allergy": allergies,
            "allergy_tone": "error" if allergies and allergies.upper() != "NKDA" else "success",
            "precautions": [
                {"label": "New Intake", "tone": "tertiary", "icon": "person_add"},
                {"label": allergies.split(",")[0].strip(), "tone": "error", "icon": ""},
            ],
            "acuity_badges": [
                {"label": "New Admission", "tone": "tertiary", "icon": "person_add"},
                {"label": "Fall Risk", "tone": "warning", "icon": "directions_walk"},
            ],
            "tags": ["new", "meds", "fall", "acuity"],
            "primary_nurse": state["shift_info"]["charge_nurse"],
            "poa": poa,
            "poa_lang": language,
            "mobility_diet": "Walker 1-Assist • Cardiac Low-Sodium",
            "swallow_note": "Regular Liquids • Whole Tablets OK",
            "status_label": "Admitted 07:42",
            "status_tone": "success",
            "next_action_label": "Open eMAR",
            "next_action_screen": "emar",
            "vitals": {
                "bp": "134/78",
                "hr": "74 bpm",
                "spo2": "97%",
                "temp": "98.4°F",
                "pain": "1 / 10",
                "recorded_at": "07:42",
                "pre_med_status": "Admission Safe",
                "pre_med_tone": "success",
            },
            "sbar": {
                "reviewed": False,
                "unread_label": "New Intake SBAR",
                "s": f"New admission from transfer ({diagnosis}). Bilingual intake interview completed with {poa.split('•')[0].strip()}; mobility baseline documented.",
                "b": f"{service_era}; Allergies: {allergies}. Extracted transfer MAR orders verified for 08:00 eMAR pass.",
                "a": "Baseline admission vitals stable (BP 134/78, HR 74, SpO2 97%); sacral skin intact per admission photo.",
                "r": "Initiate 1-person walker assist, low-sodium cardiac tray, and 08:00 admission medication reconciliation.",
                "dictation_sample": f"{full_name} settled into room {room_code}, baseline vitals stable, daughter informed of morning orientation and therapy schedule.",
                "provider_notified": "",
                "provider_notified_time": "",
                "has_emar_conflict": False,
            },
            "medications": [
                {
                    "id": "med-nav-1",
                    "name": "Lisinopril 10 mg",
                    "schedule": "1 Tablet • PO • Due 08:00 (Admission Order)",
                    "kind": "scheduled",
                    "status": "due",
                    "status_text": "Due Now",
                    "hold_banner": "Hold if SBP < 100 mmHg. Admission BP 134/78 mmHg.",
                    "note": "Reconciled from transfer MAR PDF.",
                },
                {
                    "id": "med-nav-2",
                    "name": "Furosemide 20 mg",
                    "schedule": "1 Tablet • PO • Due 08:00 (Admission Order)",
                    "kind": "scheduled",
                    "status": "due",
                    "status_text": "Due Now",
                    "hold_banner": "",
                    "note": "Post-acute CHF management; log daily standing weights.",
                },
                {
                    "id": "med-nav-3",
                    "name": "Metformin 500 mg",
                    "schedule": "1 Tablet • PO • Due 08:00 (Admission Order)",
                    "kind": "scheduled",
                    "status": "due",
                    "status_text": "Due Now",
                    "hold_banner": "",
                    "note": "Give with low-sodium cardiac diabetic breakfast.",
                },
            ],
            "rounding": {
                "in_queue": True,
                "priority": 2,
                "badge_text": "Admission Check",
                "badge_tone": "warning",
                "summary": f"New Admission • Room {room_code} orientation, skin check & initial vitals",
                "assist_badge": "1-Person Walker • Español POA",
                "next_turn_time": "09:45",
                "chips": [
                    {"label": "Sacral Skin Intact", "active": True},
                    {"label": "Call Light in Reach", "active": True},
                    {"label": "Bed Low & Locked", "active": False},
                    {"label": "Fluid Intake +240 mL", "active": False},
                ],
                "dictation_sample": f"{full_name} oriented to room {room_code}, BP 132/76, HR 72 bpm, SpO2 97%, pain 1/10, bed low and locked, call light in reach.",
            },
        }

        existing_idx = next((i for i, r in enumerate(state["residents"]) if r["id"] == res_id), None)
        if existing_idx is None:
            state["residents"].insert(1, new_resident)
            # Increment target home occupancy & decrement beds open
            for h in state["homes"]:
                if h["id"] == home_id:
                    h["occupied"] = int(h["occupied"]) + 1
                    h["beds_open"] = max(int(h["beds_open"]) - 1, 0)
                    h["high_acuity_count"] = int(h["high_acuity_count"]) + 1
                    break
            state["operational_feed"].insert(
                0,
                {
                    "id": f"feed-admit-{len(state['operational_feed']) + 1}",
                    "home_tag": f"{home_id.upper()} • NEW ADMISSION",
                    "tone": "success",
                    "message": f"{full_name} admitted to {wing_name} Rm {room_code}; active eMAR (3 orders) and initial SBAR synced.",
                },
            )
        else:
            state["residents"][existing_idx] = new_resident

        staging.update(
            {
                "admitted": True,
                "admitted_at": state["shift_info"]["clock_display"],
                "home_id": home_id,
                "full_name": full_name,
                "service_era": service_era,
                "wing_bed": wing_bed,
                "poa": poa,
                "dob": dob,
                "diagnosis": diagnosis,
                "allergies": allergies,
                "care_level": care_level,
                "language": language,
                "milestones_completed": [
                    "eligibility",
                    "family_care",
                    "benefits_directives",
                    "health_adls",
                    "packet_docs",
                ],
            }
        )
        if "idva_form_2026" in staging:
            staging["idva_form_2026"]["signoffs"] = {
                "applicant_rep": f"Signed — {poa.split('•')[0].strip()}",
                "adjutant": "Verified — Veterans' Eligibility Met",
                "medical_officer": "Medically Eligible — Skilled Nursing",
                "administrator": "Approved for Admission",
            }
        self._save_state(state)
        return {"admitted": True, "resident": new_resident}

    # -----------------------------------------------------------------------
    # Screen 4: Shift Handoff & Clinical SBAR (MedGemma 2)
    # -----------------------------------------------------------------------
    def dictate_handoff_sbar(self, resident_id: str, transcript_text: str) -> dict[str, Any]:
        """Process nurse shift-handoff dictation (MedGemma 2 in LIVE) + 24h eMAR safety cross-check."""
        state = self._load_state()
        res = next((r for r in state["residents"] if r["id"] == resident_id), None)
        if res is None:
            raise KeyError(f"Unknown resident '{resident_id}'")

        text = transcript_text.strip() or res["sbar"]["dictation_sample"]

        # Special clinical cross-check for Ray Delgado (24h eMAR Tamsulosin + orthostatic BP)
        conflict_payload: dict[str, Any] | None = None
        if resident_id == "delgado":
            seed_res = self.store.get_resident_seed()
            if self.settings.demo_mode.upper() == "LIVE":
                med_out = MedGemmaService(self.settings).draft_clinical_sbar(
                    text, seed_res["emar_24h"], seed_res["vitals_24h"]
                )
                draft = med_out["draft"]
                res["sbar"]["s"] = draft["situation"]
                res["sbar"]["b"] = draft["background"]
            else:
                res["sbar"]["s"] = f"Evening check for Raymond 'Ray' Delgado (Rm 214-A). RN dictated: \"{text}\""
                res["sbar"]["b"] = (
                    "24-hour chart cross-check: NEW order Tamsulosin 0.4 mg PO started at 17:45 (after dinner); "
                    "orthostatic BP at 19:30 dropped from 136/82 seated to 102/64 standing (-34 mmHg, HR 88). "
                    "Active cardiac medication: Carvedilol 12.5 mg PO BID."
                )
            conflict = evaluate_bedside_conflict(
                transcript_text=text,
                draft_text=f"{res['sbar']['s']}\n{res['sbar']['b']}",
                emar_24h=seed_res["emar_24h"],
                vitals_24h=seed_res["vitals_24h"],
                story_now=self.settings.demo_story_now,
            )
            conflict_payload = conflict.model_dump()
        else:
            if self.settings.demo_mode.upper() == "LIVE":
                med_out = MedGemmaService(self.settings).draft_clinical_sbar(text, [], [])
                draft = med_out["draft"]
                res["sbar"]["s"] = draft["situation"]
                res["sbar"]["b"] = draft["background"]
            else:
                res["sbar"]["s"] = text
                if "1/10" in text or "improved" in text.lower():
                    res["sbar"]["a"] = f"Updated RN clinical check: {text}"
            res["sbar"]["unread_label"] = "Dictation Synced"

        self._save_state(state)
        return {"resident": res, "conflict": conflict_payload}

    def review_or_sign_sbar(
        self,
        resident_id: str,
        rn_assessment: str = "",
        rn_recommendation: str = "",
        provider_notified_name: str = "",
        provider_notified_time: str = "",
        conflict_acknowledged: bool = False,
        transcript_text: str = "",
    ) -> dict[str, Any]:
        """Mark SBAR reviewed — enforces hard RN safety gates when an eMAR/orthostatic conflict exists."""
        state = self._load_state()
        res = next((r for r in state["residents"] if r["id"] == resident_id), None)
        if res is None:
            raise KeyError(f"Unknown resident '{resident_id}'")

        if resident_id == "delgado":
            seed_res = self.store.get_resident_seed()
            tx = transcript_text.strip() or res["sbar"]["dictation_sample"]
            draft_txt = f"{res['sbar']['s']}\n{res['sbar']['b']}"
            conflict = evaluate_bedside_conflict(
                transcript_text=tx,
                draft_text=draft_txt,
                emar_24h=seed_res["emar_24h"],
                vitals_24h=seed_res["vitals_24h"],
                story_now=self.settings.demo_story_now,
            )
            req = SBARSignRequest(
                rn_assessment=rn_assessment,
                rn_recommendation=rn_recommendation,
                provider_notified_name=provider_notified_name,
                provider_notified_time=provider_notified_time,
                conflict_acknowledged=conflict_acknowledged,
                draft_text=draft_txt,
                transcript_text=tx,
            )
            ok, errors = validate_sbar_signoff(req, conflict)
            if not ok:
                return {"ok": False, "errors": errors}
            self.store.update_overlay(
                {
                    "sbar_signed": True,
                    "rn_assessment": rn_assessment.strip(),
                    "rn_recommendation": rn_recommendation.strip(),
                    "provider_notified_name": provider_notified_name.strip(),
                    "provider_notified_time": provider_notified_time.strip(),
                    "sbar_transcript": tx,
                    "sbar_conflict_acknowledged": True,
                }
            )
            res["sbar"].update(
                {
                    "reviewed": True,
                    "unread_label": "Signed",
                    "a": rn_assessment.strip(),
                    "r": rn_recommendation.strip(),
                    "provider_notified": provider_notified_name.strip(),
                    "provider_notified_time": provider_notified_time.strip(),
                }
            )
            state["operational_feed"].insert(
                0,
                {
                    "id": f"feed-sbar-{len(state['operational_feed']) + 1}",
                    "home_tag": "LASALLE • SBAR SIGNED",
                    "tone": "success",
                    "message": f"RN SBAR signed for Raymond Delgado with provider notification ({provider_notified_name.strip()} at {provider_notified_time.strip()}); VA Survey Binder updated.",
                },
            )
        else:
            res["sbar"]["reviewed"] = True
            res["sbar"]["unread_label"] = "Reviewed"
            if rn_assessment.strip():
                res["sbar"]["a"] = rn_assessment.strip()
            if rn_recommendation.strip():
                res["sbar"]["r"] = rn_recommendation.strip()

        self._save_state(state)
        return {"ok": True, "resident": res}

    def sign_full_shift_handoff(self) -> dict[str, Any]:
        """Mark all standard unread shift handoffs as reviewed (preserves unresolved conflict gates)."""
        state = self._load_state()
        signed_count = 0
        for res in state["residents"]:
            if not res["sbar"].get("reviewed") and not res["sbar"].get("has_emar_conflict"):
                res["sbar"]["reviewed"] = True
                res["sbar"]["unread_label"] = "Reviewed"
                signed_count += 1
        self._save_state(state)
        return {"signed_count": signed_count}

    # -----------------------------------------------------------------------
    # Screen 5: Medication Pass (eMAR)
    # -----------------------------------------------------------------------
    def perform_emar_action(
        self,
        resident_id: str,
        med_id: str,
        action: str,
        note: str = "",
    ) -> dict[str, Any]:
        """Administer, hold, or close PRN reassessment for an eMAR medication order."""
        state = self._load_state()
        res = next((r for r in state["residents"] if r["id"] == resident_id), None)
        if res is None:
            raise KeyError(f"Unknown resident '{resident_id}'")

        med = next((m for m in res.get("medications", []) if m["id"] == med_id), None)
        if med is None:
            raise KeyError(f"Unknown medication '{med_id}'")

        clock = state["shift_info"]["clock_display"].split(" ")[0]
        act = action.lower()
        if act == "administer":
            med["status"] = "given"
            med["status_text"] = f"Given {clock}"
            if resident_id == "delgado" and med_id == "med-ray-1":
                self.store.update_overlay(
                    {
                        "intake_med_confirmed": True,
                        "intake_confirmed_by": "S. Mitchell, RN (LaSalle)",
                        "intake_confirmed_at": self.settings.demo_story_now,
                    }
                )
        elif act == "hold":
            med["status"] = "held"
            med["status_text"] = f"Held {clock}"
            if note:
                med["note"] = f"Held ({clock}): {note}"
        elif act == "prn_close":
            med["status"] = "closed"
            med["status_text"] = "Closed 1/10"
        else:
            raise ValueError(f"Unsupported eMAR action: {action}")

        # Recompute facility eMAR on-time metric slightly upward on completion
        remaining_for_res = sum(
            1 for m in res.get("medications", []) if m.get("status") in ("due", "prn_check")
        )
        if remaining_for_res == 0 and "meds" in res.get("tags", []):
            res["tags"] = [t for t in res["tags"] if t != "meds"]

        self._save_state(state)
        return {"medication": med, "remaining_for_resident": remaining_for_res}

    # -----------------------------------------------------------------------
    # Screen 6: Care Rounding & Vitals (MedGemma 2)
    # -----------------------------------------------------------------------
    def extract_rounding_from_dictation(self, resident_id: str, transcript_text: str) -> dict[str, Any]:
        """Parse bedside rounding voice dictation into vitals & care chips (MedGemma 2 when LIVE)."""
        state = self._load_state()
        res = next((r for r in state["residents"] if r["id"] == resident_id), None)
        if res is None:
            raise KeyError(f"Unknown resident '{resident_id}'")

        text = transcript_text.strip() or res["rounding"]["dictation_sample"]

        if self.settings.demo_mode.upper() == "LIVE":
            out = MedGemmaService(self.settings).extract_bedside_rounding(text)
            return {"transcript": text, **out["rounding"]}

        # Deterministic clinical parser for offline demo mode
        bp_m = re.search(r"\b(\d{2,3})\s*(?:/|over)\s*(\d{2,3})\b", text, re.IGNORECASE)
        hr_m = re.search(r"\b(?:hr|heart rate|pulse)\s*[:=]?\s*(\d{2,3})\b", text, re.IGNORECASE)
        spo2_m = re.search(r"\b(?:spo2|o2|oxygen|sat)\s*[:=]?\s*(\d{2,3})\s*%?", text, re.IGNORECASE)
        pain_m = re.search(r"\bpain\s*[:=]?\s*(\d{1,2})\s*(?:/|of|out of)?\s*10\b", text, re.IGNORECASE)

        bp = f"{bp_m.group(1)}/{bp_m.group(2)}" if bp_m else res["vitals"]["bp"]
        hr = f"{hr_m.group(1)} bpm" if hr_m else res["vitals"]["hr"]
        spo2 = f"{spo2_m.group(1)}%" if spo2_m else res["vitals"]["spo2"]
        pain = f"{pain_m.group(1)} / 10" if pain_m else res["vitals"]["pain"]

        lower = text.lower()
        chips: list[str] = []
        if "left side" in lower or "turned" in lower:
            chips.append("Turned Left Side")
        if "skin intact" in lower or "sacral" in lower:
            chips.append("Sacral Skin Intact")
        if "240" in lower or "water" in lower or "drank" in lower or "fluid" in lower:
            chips.append("Fluid Intake +240 mL")
        if "call light" in lower:
            chips.append("Call Light in Reach")
        if "bed low" in lower or "locked" in lower:
            chips.append("Bed Low & Locked")
        if "upright" in lower or "recliner" in lower:
            chips.append("Head of Bed Elevated 45°")
        if "nasal cannula" in lower or "2l" in lower:
            chips.append("O2 Tubing & Flow Verified")

        return {
            "transcript": text,
            "bp": bp,
            "hr": hr,
            "spo2": spo2,
            "pain": pain,
            "completed_care_chips": chips,
            "clinical_note": text,
        }

    def save_rounding_entry(
        self,
        resident_id: str,
        bp: str,
        hr: str,
        spo2: str,
        pain: str,
        active_chips: list[str],
        note: str = "",
    ) -> dict[str, Any]:
        """Persist completed bedside rounding entry & update Census + Rounding badges."""
        state = self._load_state()
        res = next((r for r in state["residents"] if r["id"] == resident_id), None)
        if res is None:
            raise KeyError(f"Unknown resident '{resident_id}'")

        clock = state["shift_info"]["clock_display"].split(" ")[0]
        res["vitals"]["bp"] = bp.strip() or res["vitals"]["bp"]
        res["vitals"]["hr"] = hr.strip() or res["vitals"]["hr"]
        res["vitals"]["spo2"] = spo2.strip() or res["vitals"]["spo2"]
        res["vitals"]["pain"] = pain.strip() or res["vitals"]["pain"]
        res["vitals"]["recorded_at"] = clock

        active_set = {c.replace(" ✓", "").strip().lower() for c in active_chips}
        for chip in res["rounding"]["chips"]:
            chip["active"] = chip["label"].lower() in active_set

        res["rounding"]["badge_text"] = f"Done {clock}"
        res["rounding"]["badge_tone"] = "success"
        res["rounding"]["summary"] = (
            f"Vitals {res['vitals']['bp']} • SpO2 {res['vitals']['spo2']} • "
            + (", ".join(active_chips[:2]) if active_chips else "Rounding completed")
        )
        res["rounding"]["priority"] = 4

        # Reflect improved status on Veteran Census & Shift Handoff!
        if resident_id == "oconnor":
            res["status_label"] = f"Turn Done {clock}"
            res["status_tone"] = "success"
            res["precautions"] = [{"label": "Q2H On Track", "tone": "success", "icon": "check_circle"}]
            res["acuity_badges"] = [{"label": "Turn Logged", "tone": "success", "icon": "check_circle"}]
        elif resident_id == "washington":
            res["status_label"] = f"SpO2 {res['vitals']['spo2']}"
            res["status_tone"] = "success" if "95" in res["vitals"]["spo2"] or "96" in res["vitals"]["spo2"] else "warning"
        elif resident_id == "delgado":
            res["status_label"] = f"BP {res['vitals']['bp']}"

        if note.strip():
            res["sbar"]["a"] = (res["sbar"].get("a") + " " if res["sbar"].get("a") else "") + note.strip()

        self._save_state(state)
        return {"resident": res}

    # -----------------------------------------------------------------------
    # Screen 7: Unified Facility Schedule (Staff Shifts, Activities, Visits & Tours)
    # -----------------------------------------------------------------------
    def _recalculate_home_shift_health(self, state: dict[str, Any], home_id: str, delta_pct: float = 0.0) -> None:
        sched = state.get("facility_schedule") or {}
        shifts = sched.get("staff_shifts") or []
        home = next((h for h in state["homes"] if h["id"] == home_id), None)
        if not home:
            return
        if delta_pct != 0.0:
            home["staffing_pct"] = round(min(max(float(home["staffing_pct"]) + delta_pct, 84.0), 99.5), 1)
        open_for_home = [
            s for s in shifts
            if s.get("home_id") == home_id and s.get("status") in ("open_calloff", "open_float")
        ]
        if home_id == "chicago":
            if len(open_for_home) == 0:
                home["survey_status"] = "Compliant"
                home["survey_tone"] = "success"
                home["status"] = "ok"
            else:
                home["survey_status"] = f"{len(open_for_home)} CNA Float Needed"
                home["survey_tone"] = "warning"
                home["status"] = "watch"

    def assign_shift_float(
        self,
        shift_id: str,
        staff_name: str = "",
        float_id: str = "",
        note: str = "",
    ) -> dict[str, Any]:
        """Assign a vetted float or relief clinician to fill an open shift."""
        state = self._load_state()
        sched = state.setdefault("facility_schedule", {})
        shifts = sched.setdefault("staff_shifts", [])
        floats = sched.setdefault("available_floats", [])

        shift = next((s for s in shifts if s["id"] == shift_id), None)
        if not shift:
            raise KeyError(f"Unknown shift_id: {shift_id}")

        chosen_name = staff_name.strip()
        float_rec = None
        if float_id:
            float_rec = next((f for f in floats if f["id"] == float_id), None)
            if float_rec:
                chosen_name = chosen_name or float_rec["name"]
                float_rec["assigned_shift_id"] = shift_id
        if not chosen_name:
            raise ValueError("Please select a float clinician or enter a staff name.")

        was_open = shift.get("status") in ("open_calloff", "open_float")
        shift["staff_name"] = chosen_name
        shift["status"] = "covered_float"
        shift["note"] = note.strip() or (
            f"Backfilled via {float_rec['home_base']} ({float_rec['availability']})"
            if float_rec
            else "Covered via regional float assignment"
        )

        if was_open:
            self._recalculate_home_shift_health(state, shift["home_id"], delta_pct=2.0)

        state["operational_feed"].insert(
            0,
            {
                "id": f"feed-shf-{len(state['operational_feed']) + 1}",
                "home_tag": f"{shift['home_id'].upper()} • SHIFT COVERED",
                "tone": "success",
                "message": (
                    f"{chosen_name} confirmed for {shift['home_short_name']} — {shift['wing']} "
                    f"({shift['shift_period']} {shift['hours']}, {shift['role']})."
                ),
            },
        )
        self._save_state(state)
        return {"ok": True, "shift": shift}

    def update_shift_status(self, shift_id: str, status: str, note: str = "") -> dict[str, Any]:
        """Update shift roster status (e.g., report a call-off or mark clinician on duty)."""
        allowed = {"on_duty", "scheduled", "open_calloff", "open_float", "covered_float"}
        norm_status = status.strip().lower()
        if norm_status not in allowed:
            raise ValueError(f"Unsupported shift status: {status}")

        state = self._load_state()
        sched = state.setdefault("facility_schedule", {})
        shifts = sched.setdefault("staff_shifts", [])
        floats = sched.setdefault("available_floats", [])
        shift = next((s for s in shifts if s["id"] == shift_id), None)
        if not shift:
            raise KeyError(f"Unknown shift_id: {shift_id}")

        prev_open = shift.get("status") in ("open_calloff", "open_float")
        now_open = norm_status in ("open_calloff", "open_float")
        shift["status"] = norm_status
        if norm_status == "open_calloff":
            # Free any previously assigned float if re-opened
            for fl in floats:
                if fl.get("assigned_shift_id") == shift_id:
                    fl.pop("assigned_shift_id", None)
            shift["staff_name"] = "Unassigned — Call-Off"
            shift["note"] = note.strip() or "Call-off reported — float backfill requested"
        elif norm_status == "open_float":
            for fl in floats:
                if fl.get("assigned_shift_id") == shift_id:
                    fl.pop("assigned_shift_id", None)
            shift["staff_name"] = "Open Float Slot"
            shift["note"] = note.strip() or "Regional float pool requested"
        elif note.strip():
            shift["note"] = note.strip()

        if now_open and not prev_open:
            self._recalculate_home_shift_health(state, shift["home_id"], delta_pct=-1.8)
            state["operational_feed"].insert(
                0,
                {
                    "id": f"feed-calloff-{len(state['operational_feed']) + 1}",
                    "home_tag": f"{shift['home_id'].upper()} • OPEN SHIFT",
                    "tone": "warning",
                    "message": (
                        f"Call-off logged for {shift['home_short_name']} ({shift['wing']} • "
                        f"{shift['shift_period']} {shift['role']}); regional float pool notified."
                    ),
                },
            )
        elif prev_open and not now_open:
            self._recalculate_home_shift_health(state, shift["home_id"], delta_pct=1.8)

        self._save_state(state)
        return {"ok": True, "shift": shift}

    def add_staff_shift(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Add a new clinical coverage shift to the facility roster."""
        state = self._load_state()
        sched = state.setdefault("facility_schedule", {})
        shifts = sched.setdefault("staff_shifts", [])

        home_id = str(payload.get("home_id") or "quincy").strip().lower()
        home = next((h for h in state["homes"] if h["id"] == home_id), state["homes"][0])
        shift_period = str(payload.get("shift_period") or "Day").strip().title()
        hours_map = {"Day": "07:00–15:00", "Evening": "15:00–23:00", "Night": "23:00–07:00"}
        hours = hours_map.get(shift_period, "07:00–15:00")
        day_key = str(payload.get("day_key") or sched.get("today_day_key") or "wed").strip().lower()
        day_lookup = {d["key"]: d["label"] for d in (sched.get("week_days") or [])}
        if day_key not in day_lookup:
            day_key = "wed"
        role = str(payload.get("role") or "RN").strip().upper()
        staff_name = str(payload.get("staff_name") or "").strip()
        is_open = not staff_name or staff_name.lower().startswith("open")
        status = "open_float" if is_open else str(payload.get("status") or "scheduled").strip().lower()

        new_shift = {
            "id": f"shf-{home['id'][:3]}-{day_key}-{len(shifts) + 1}",
            "home_id": home["id"],
            "home_short_name": home["short_name"],
            "wing": str(payload.get("wing") or home.get("default_wing") or "Main Wing").strip(),
            "day_key": day_key,
            "date_label": day_lookup.get(day_key, "Wed, Jan 13"),
            "shift_period": shift_period,
            "hours": hours,
            "role": role,
            "staff_name": staff_name if not is_open else "Open Float Slot",
            "assignment": str(payload.get("assignment") or f"{role} Floor Coverage").strip(),
            "status": status,
            "note": str(payload.get("note") or ("Float coverage requested" if is_open else "Added to calendar roster")).strip(),
        }
        shifts.insert(0, new_shift)
        if is_open:
            self._recalculate_home_shift_health(state, home["id"], delta_pct=-1.2)
        self._save_state(state)
        return {"ok": True, "shift": new_shift}

    def move_staff_shift(
        self,
        shift_id: str,
        day_key: str | None = None,
        shift_period: str | None = None,
        home_id: str | None = None,
        wing: str | None = None,
        staff_name: str | None = None,
    ) -> dict[str, Any]:
        """Move a nurse/CNA shift card to another day, shift period, wing, or facility on the calendar."""
        state = self._load_state()
        sched = state.setdefault("facility_schedule", {})
        shifts = sched.setdefault("staff_shifts", [])
        shift = next((s for s in shifts if s["id"] == shift_id), None)
        if not shift:
            raise KeyError(f"Unknown shift_id: {shift_id}")

        hours_map = {"Day": "07:00–15:00", "Evening": "15:00–23:00", "Night": "23:00–07:00"}
        day_order = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        period_order = {"Day": 0, "Evening": 1, "Night": 2}
        day_lookup = {d["key"]: d["label"] for d in (sched.get("week_days") or [])}

        target_dk = day_key.strip().lower() if day_key else str(shift.get("day_key") or "wed").lower()
        if target_dk not in day_lookup:
            raise ValueError(f"Invalid day_key: {day_key}")
        target_sp = shift_period.strip().title() if shift_period else str(shift.get("shift_period") or "Day").title()
        if target_sp not in hours_map:
            raise ValueError(f"Invalid shift_period: {shift_period}")
        target_staff = (staff_name.strip() if (staff_name is not None and staff_name.strip()) else str(shift.get("staff_name") or "")).strip()

        # Safety Guards: Block double-booking and zero-rest back-to-back fatigue turnarounds (<8h rest)
        if target_staff and not target_staff.lower().startswith("open"):
            target_slot = day_order.index(target_dk) * 3 + period_order[target_sp]
            for other in shifts:
                if other["id"] == shift["id"]:
                    continue
                if str(other.get("status") or "").lower().startswith("open"):
                    continue
                if str(other.get("staff_name") or "").strip().lower() != target_staff.lower():
                    continue
                o_dk = str(other.get("day_key") or "wed").lower()
                o_sp = str(other.get("shift_period") or "Day").title()
                if o_dk not in day_order or o_sp not in period_order:
                    continue
                o_slot = day_order.index(o_dk) * 3 + period_order[o_sp]
                if o_slot == target_slot:
                    raise ValueError(
                        f"Double-booking blocked: {target_staff} is already scheduled on "
                        f"{day_lookup.get(o_dk, o_dk)} {o_sp} Shift ({other.get('home_short_name', '')} — {other.get('wing', '')})."
                    )
                if abs(o_slot - target_slot) == 1:
                    raise ValueError(
                        f"Fatigue guard blocked (8h rest required): {target_staff} works adjacent "
                        f"{day_lookup.get(o_dk, o_dk)} {o_sp} Shift — moving to {day_lookup.get(target_dk, target_dk)} "
                        f"{target_sp} Shift leaves 0 hours of rest."
                    )

        prev_home_id = shift["home_id"]
        prev_wing = shift["wing"]
        prev_dk = str(shift.get("day_key") or "wed").lower()
        prev_sp = str(shift.get("shift_period") or "Day").title()

        if day_key:
            shift["day_key"] = target_dk
            shift["date_label"] = day_lookup[target_dk]

        if shift_period:
            shift["shift_period"] = target_sp
            shift["hours"] = hours_map[target_sp]

        if home_id:
            hid = home_id.strip().lower()
            target_home = next((h for h in state["homes"] if h["id"] == hid), None)
            if target_home:
                shift["home_id"] = target_home["id"]
                shift["home_short_name"] = target_home["short_name"]
                if not wing:
                    shift["wing"] = target_home.get("default_wing") or shift["wing"]

        if wing and wing.strip():
            shift["wing"] = wing.strip()

        if staff_name is not None and staff_name.strip():
            shift["staff_name"] = staff_name.strip()
            if shift.get("status") in ("open_calloff", "open_float"):
                shift["status"] = "covered_float"
                self._recalculate_home_shift_health(state, shift["home_id"], delta_pct=2.0)

        # Non-blocking Illinois 210 ILCS 45 / 77 IAC 300 RN Wing Coverage Warning
        coverage_warning = ""
        if str(shift.get("role") or "").upper() == "RN" and (
            prev_dk != shift["day_key"] or prev_sp != shift["shift_period"] or prev_home_id != shift["home_id"]
        ):
            remaining_rns = sum(
                1
                for s in shifts
                if s["id"] != shift["id"]
                and s.get("home_id") == prev_home_id
                and str(s.get("day_key") or "wed").lower() == prev_dk
                and str(s.get("shift_period") or "Day").title() == prev_sp
                and str(s.get("role") or "").upper() == "RN"
                and not str(s.get("status") or "").lower().startswith("open")
            )
            if remaining_rns == 0:
                coverage_warning = (
                    f"RN coverage warning: {prev_wing} now has 0 RNs scheduled on "
                    f"{day_lookup.get(prev_dk, prev_dk)} {prev_sp} Shift — consider assigning a float RN."
                )

        shift["note"] = f"Moved on calendar → {shift['date_label']} • {shift['shift_period']} ({shift['wing']})"
        state["operational_feed"].insert(
            0,
            {
                "id": f"feed-move-{len(state['operational_feed']) + 1}",
                "home_tag": f"{shift['home_id'].upper()} • ROSTER UPDATED",
                "tone": "secondary",
                "message": (
                    f"{shift['staff_name']} moved to {shift['date_label']} {shift['shift_period']} Shift "
                    f"({shift['home_short_name']} — {shift['wing']})."
                ),
            },
        )
        self._save_state(state)
        return {"ok": True, "shift": shift, "warning": coverage_warning}

    def update_activity_status(self, activity_id: str, status: str) -> dict[str, Any]:
        """Update status of a daily resident therapy, VA appointment, dining, or activity session."""
        allowed = {"scheduled", "in_progress", "completed", "rescheduled"}
        norm = status.strip().lower()
        if norm not in allowed:
            raise ValueError(f"Unsupported activity status: {status}")

        state = self._load_state()
        sched = state.setdefault("facility_schedule", {})
        acts = sched.setdefault("resident_schedule", [])
        act = next((a for a in acts if a["id"] == activity_id), None)
        if not act:
            raise KeyError(f"Unknown activity_id: {activity_id}")

        act["status"] = norm
        self._save_state(state)
        return {"ok": True, "activity": act}

    def add_resident_activity(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Schedule a new resident therapy session, VA appointment, dining event, or community activity."""
        state = self._load_state()
        sched = state.setdefault("facility_schedule", {})
        acts = sched.setdefault("resident_schedule", [])

        home_id = str(payload.get("home_id") or "quincy").strip().lower()
        home = next((h for h in state["homes"] if h["id"] == home_id), state["homes"][0])
        cat = str(payload.get("category") or "therapy").strip().lower()
        cat_labels = {
            "therapy": "Therapy & Rehab",
            "va_appointment": "VA Appointments",
            "activity": "Activities",
            "dining": "Dining & Nutrition",
        }
        title = str(payload.get("title") or "").strip()
        if not title:
            raise ValueError("Please enter a session or appointment title.")

        new_act = {
            "id": f"act-{len(acts) + 1}",
            "time": str(payload.get("time") or "14:00").strip(),
            "end_time": str(payload.get("end_time") or "14:45").strip(),
            "home_id": home["id"],
            "home_short_name": home["short_name"],
            "category": cat if cat in cat_labels else "activity",
            "category_label": cat_labels.get(cat, "Activities"),
            "title": title,
            "resident_name": str(payload.get("resident_name") or f"{home['default_wing']} Residents").strip(),
            "location": str(payload.get("location") or home.get("default_wing") or "Main Lounge").strip(),
            "lead": str(payload.get("lead") or home.get("charge_nurse") or "Clinical Team").strip(),
            "clinical_note": str(payload.get("clinical_note") or "Standard mobility & safety precautions").strip(),
            "status": "scheduled",
        }
        acts.append(new_act)
        acts.sort(key=lambda item: str(item.get("time") or "99:99"))
        self._save_state(state)
        return {"ok": True, "activity": new_act}

    def update_visit_status(self, visit_id: str, status: str) -> dict[str, Any]:
        """Check in, confirm, or complete a family visit, Adjutant tour, or move-in appointment."""
        allowed = {"pending", "confirmed", "checked_in", "completed"}
        norm = status.strip().lower()
        if norm not in allowed:
            raise ValueError(f"Unsupported visit status: {status}")

        state = self._load_state()
        sched = state.setdefault("facility_schedule", {})
        visits = sched.setdefault("visits_and_tours", [])
        visit = next((v for v in visits if v["id"] == visit_id), None)
        if not visit:
            raise KeyError(f"Unknown visit_id: {visit_id}")

        visit["status"] = norm
        if norm == "checked_in":
            state["operational_feed"].insert(
                0,
                {
                    "id": f"feed-vst-{len(state['operational_feed']) + 1}",
                    "home_tag": f"{visit['home_id'].upper()} • VISITOR CHECK-IN",
                    "tone": "secondary",
                    "message": (
                        f"{visit['visitor_name']} checked in at {visit['home_short_name']} "
                        f"({visit['type_label']} — {visit['resident_or_applicant']})."
                    ),
                },
            )
        self._save_state(state)
        return {"ok": True, "visit": visit}

    def add_visit_or_tour(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Schedule a new family visit, Adjutant campus tour, move-in orientation, or ARC review."""
        state = self._load_state()
        sched = state.setdefault("facility_schedule", {})
        visits = sched.setdefault("visits_and_tours", [])

        home_id = str(payload.get("home_id") or "quincy").strip().lower()
        home = next((h for h in state["homes"] if h["id"] == home_id), state["homes"][0])
        vtype = str(payload.get("visit_type") or "family_visit").strip().lower()
        type_labels = {
            "family_visit": "Family Visit",
            "admission_tour": "Adjutant Tour",
            "move_in": "Move-In & Orientation",
            "arc_review": "ARC Clinical Review",
        }
        lang = str(payload.get("language") or "en").strip().lower()
        lang_labels = {"en": "English", "es": "Español", "pl": "Polski", "tl": "Tagalog", "zh": "中文"}

        visitor_name = str(payload.get("visitor_name") or "").strip()
        resident_or_applicant = str(payload.get("resident_or_applicant") or "").strip()
        if not visitor_name or not resident_or_applicant:
            raise ValueError("Please provide both the visitor name and resident/applicant name.")

        new_visit = {
            "id": f"vst-{len(visits) + 1}",
            "date_label": str(payload.get("date_label") or "Today • 15:00 CST").strip(),
            "home_id": home["id"],
            "home_short_name": home["short_name"],
            "visit_type": vtype if vtype in type_labels else "family_visit",
            "type_label": type_labels.get(vtype, "Family Visit"),
            "resident_or_applicant": resident_or_applicant,
            "visitor_name": visitor_name,
            "visitor_count": max(int(payload.get("visitor_count") or 1), 1),
            "language": lang,
            "language_label": lang_labels.get(lang, "English"),
            "host": str(
                payload.get("host")
                or (
                    f"Office of the Adjutant — {home['short_name'].replace(' Home', '')}"
                    if vtype in ("admission_tour", "move_in", "arc_review")
                    else f"{home.get('default_wing', 'Main')} Reception Desk"
                )
            ).strip(),
            "notes": str(payload.get("notes") or "Scheduled via IDVA ValorCare Facility Schedule").strip(),
            "status": "confirmed",
            "application_id": payload.get("application_id") or None,
        }
        visits.insert(0, new_visit)
        state["operational_feed"].insert(
            0,
            {
                "id": f"feed-book-{len(state['operational_feed']) + 1}",
                "home_tag": f"{home['id'].upper()} • {new_visit['type_label'].upper()}",
                "tone": "tertiary",
                "message": (
                    f"Scheduled {new_visit['type_label']} at {home['short_name']} ({new_visit['date_label']}): "
                    f"{visitor_name} for {resident_or_applicant}."
                ),
            },
        )
        self._save_state(state)
        return {"ok": True, "visit": new_visit}

    # -----------------------------------------------------------------------
    # Floating ValorCare Multi-Modal AI Assistant
    # (MedGemma 2 for clinical questions, Gemini 3.8 Flash for general/family/veteran/exec)
    # -----------------------------------------------------------------------
    def _answer_idva_public_knowledge(
        self,
        q_lower: str,
        state: dict[str, Any],
        active_home: dict[str, Any],
    ) -> str | None:
        """Rich Illinois VA Veterans' Homes knowledge base (sourced from veterans.illinois.gov)."""
        if any(k in q_lower for k in ("document", "paperwork", "dd-214", "dd214", "bring", "move-in", "move in", "checklist", "what do i need", "required")):
            return (
                "To apply for an Illinois Veterans' Home, you'll need: (1) Military Discharge papers (DD-214), "
                "(2) Recent physician History & Physical and 90-day medical/nursing notes, "
                "(3) Immunization records (TB/Mantoux, Flu, Pneumonia, and COVID-19), "
                "(4) Medicare Part A & B and VA disability award letter (if applicable), and "
                "(5) Healthcare & Financial Power of Attorney or Advance Directives. "
                "You can upload these directly on the Admissions & Intake page."
            )
        if any(k in q_lower for k in ("5 home", "five home", "which home", "all home", "locations", "where are", "compare", "list of home")):
            return (
                "Illinois operates 5 State Veterans' Homes: "
                "Quincy (Skilled Nursing, Memory Care & Independent Living — Veterans, Spouses & Gold Star), "
                "Manteno (Skilled Nursing, Memory Care & Prince Home for homeless veterans — Veterans & Gold Star), "
                "LaSalle (Skilled Nursing & secure Memory Care — Veterans & Gold Star), "
                "Chicago (Urban Skilled Nursing & Memory Care — Veterans & Gold Star), and "
                "Anna (Skilled Nursing & Independent Living — Veterans, Spouses & Gold Star). "
                "You can apply to one or multiple homes in a single application."
            )
        if any(k in q_lower for k in ("eligib", "qualify", "who can", "spouse", "widow", "gold star", "residen", "honorable")):
            return (
                "Honorably discharged U.S. veterans who served on active duty and meet Illinois residency guidelines "
                "are eligible for all 5 Illinois Veterans' Homes. Qualifying spouses and surviving spouses (widows/widowers) "
                "may apply to Quincy and Anna, and Gold Star parents/families are welcome at all 5 homes."
            )
        if any(k in q_lower for k in ("memory care", "dementia", "alzheimer")):
            return (
                "Secure Memory Care units for veterans living with Alzheimer's or dementia are available at "
                "Quincy, Manteno, LaSalle, and Chicago Veterans' Homes. Each unit provides 24/7 specialized nursing, "
                "structured daily activities, and family care coordination."
            )
        if any(k in q_lower for k in ("independent living", "domiciliary")):
            return (
                "Independent Living (Domiciliary) is available at the Quincy and Anna Illinois Veterans' Homes "
                "for veterans and qualifying spouses who can manage daily living independently while enjoying "
                "community dining, activities, and on-campus medical support."
            )
        if "prince home" in q_lower or "homeless" in q_lower:
            return (
                "The Prince Home at Manteno Veterans' Home offers 15 private residential suites specifically for "
                "homeless Illinois veterans, providing transitional housing, meals, healthcare access, and case management."
            )
        if any(k in q_lower for k in ("fee", "cost", "pay", "price", "charge", "asset", "1659", "1,659", "70%", "51.41", "afford", "included", "cover")):
            return (
                "Inability to pay never prevents admission to an Illinois Veterans' Home. Monthly fees are based strictly "
                "on monthly income (your home, savings, and assets are never taken) and capped at $1,659/month maximum. "
                "Veterans rated 70%–100% service-connected by the VA pay $0/month. Fees cover your room, meals, "
                "24/7 nursing & physician care, medications, therapy, VA hospital transport, laundry, and activities."
            )
        if any(k in q_lower for k in ("how do i apply", "how to apply", "start application", "apply online", "application")):
            return (
                "You can apply right here on the Admissions & Intake page — by voice, typing, or uploading your documents "
                "in English, Español, Polski, or Tagalog. Select one or multiple Illinois Veterans' Homes, and click "
                "'Generate & Submit Application' to send your completed packet directly to each home."
            )
        if any(k in q_lower for k in ("visit", "visiting", "hour", "tour")):
            return (
                f"Daily visiting hours are 8:00 AM – 8:00 PM at {active_home['full_name']} and all 5 Illinois Veterans' Homes. "
                "You can also schedule an in-person or virtual family tour on the Schedule page or by calling the home's Admissions Office."
            )
        if any(k in q_lower for k in ("contact", "phone", "number", "address", "call", "crisis", "988")):
            return (
                "For Illinois Veterans' Homes admissions & benefits help, call 1-800-437-9824 or IDVA Headquarters at (217) 782-6641. "
                "Direct home admissions lines: Quincy (217) 222-8641, Manteno (815) 907-3506, LaSalle (815) 223-0303, "
                "Chicago (773) 685-6200, and Anna (618) 833-6302. For urgent 24/7 support, dial 988 and press 1 for the Veterans Crisis Line."
            )
        if any(hname in q_lower for hname in ("quincy", "manteno", "lasalle", "chicago", "anna")):
            matched_id = next(h for h in ("quincy", "manteno", "lasalle", "chicago", "anna") if h in q_lower)
            prof = get_home_profile(matched_id)
            return (
                f"{prof['full_name']} ({prof['street_address']} • Admissions: {prof['admissions_phone']}) — "
                f"{prof['official_capacity_summary']}. "
                + (
                    "Welcomes Veterans, qualifying Spouses/Widow(er)s & Gold Star families."
                    if prof["accepts_spouses"]
                    else "Serves Veterans & Gold Star families (spouses are welcomed at Quincy & Anna)."
                )
            )
        if any(k in q_lower for k in ("waitlist", "wait list", "queue", "how long")):
            wl = self._recompute_waitlists(state)
            summary = ", ".join(
                f"{h['short_name'].replace(' Home', '')}: {h.get('beds_open', 0)} open beds / {wl.get(h['id'], {}).get('total_waitlisted', 0)} waiting"
                for h in state["homes"]
            )
            return (
                f"Current availability across Illinois Veterans' Homes: {summary}. "
                "You can apply to multiple homes at once and check your live waitlist position anytime under Admissions & Intake."
            )
        if any(k in q_lower for k in ("language", "spanish", "español", "polish", "polski", "tagalog", "translat")):
            return (
                "The Illinois Veterans' Homes Portal and ValorCare Assistant support English, Español, Polski, and Tagalog "
                "for both text chat, 2-way live voice, and guided admissions applications."
            )
        if any(re.search(rf"\b{kw}\b", q_lower) for kw in ("hello", "hi", "hey", "help", "good morning", "good afternoon", "good evening", "hola")) and len(q_lower.split()) <= 6:
            return (
                "Hello! I'm your ValorCare Assistant for Illinois Veterans' Homes. Ask me anything by chat or 2-way voice — "
                "such as eligibility, comparing our 5 homes, monthly fees & VA 70%+ exemptions, required documents, visiting hours, or how to apply."
            )
        return None

    def _generate_live_conversational_reply(
        self,
        state: dict[str, Any],
        question: str,
        persona: str,
        language: str,
        active_home: dict[str, Any],
        history: list[dict[str, str]],
        voice_mode: bool = True,
    ) -> tuple[str, str] | None:
        """Generate a warm, grounded, multi-turn conversational answer via Vertex AI global Flash."""
        if os.environ.get("PYTEST_CURRENT_TEST"):
            return None
        try:
            client = _get_vertex_stt_client()
            wl_summary = self._recompute_waitlists(state)

            homes_brief = "; ".join(
                f"{h['short_name']} ({h.get('beds_open', 0)} open beds, "
                f"{wl_summary.get(h['id'], {}).get('total_waitlisted', 0)} waitlisted)"
                for h in state["homes"]
            )
            is_public_or_family = persona in ("public", "family", "veteran")
            staff_extra = ""
            if not is_public_or_family:
                badges = self._compute_badges(state)
                ss = self._compute_schedule_summary(state)
                residents_brief = "; ".join(
                    f"{r['name']} (Rm {r['room']}, {r['home_id']}, BP {r['vitals']['bp']}, HR {r['vitals']['hr']}, "
                    f"SpO2 {r['vitals']['spo2']}, dx: {r['primary_dx']}, meds: {', '.join(m['name'] for m in r.get('medications', [])[:3])})"
                    for r in state["residents"][:8]
                )
                open_shifts = [
                    f"{s['home_short_name']} {s['wing']} {s['shift_period']} {s['role']}"
                    for s in (state.get("facility_schedule") or {}).get("staff_shifts", [])
                    if s.get("status") in ("open_calloff", "open_float")
                ]
                staff_extra = (
                    f"Active Residents: {residents_brief}.\n"
                    f"Live Counts: {badges['unread_sbar_count']} SBARs awaiting review, {badges['meds_due_count']} meds due, "
                    f"{ss['open_shifts']} open shifts ({', '.join(open_shifts) or 'none'}).\n"
                )

            hist_lines = []
            for turn in (history or [])[-8:]:
                role_lbl = "User" if turn.get("role") == "user" else "Assistant"
                txt = str(turn.get("text") or "").strip()
                if txt:
                    hist_lines.append(f"{role_lbl}: {txt}")
            hist_block = "\n".join(hist_lines) if hist_lines else "(Start of conversation)"

            persona_tone = {
                "public": "speaking warmly and clearly with a veteran or family member exploring Illinois Veterans' Homes",
                "family": "speaking warmly with a veteran's family member or POA",
                "veteran": "speaking kindly and clearly with a veteran resident",
            }.get(persona, "speaking concisely and warmly with Illinois Veterans' Homes clinical or operations staff")

            lang_name = {"es": "Spanish", "pl": "Polish", "tl": "Tagalog", "zh": "Chinese"}.get(language, "English")
            translate_instr = (
                f"Also provide a natural {lang_name} translation."
                if language != "en"
                else "Set translated_reply to an empty string."
            )
            length_instr = (
                "Reply in 1–2 short, natural spoken sentences (max 40 words) as if talking live on a two-way voice call."
                if voice_mode
                else "Reply in 2–4 clear, helpful, friendly sentences in plain English."
            )

            prompt = (
                f"You are the ValorCare Assistant for the Illinois Department of Veterans' Affairs, {persona_tone}. "
                f"Active home: {active_home['full_name']}. Visiting hours: 8:00 AM – 8:00 PM daily at all 5 homes. "
                f"Official Illinois Veterans' Homes Information (veterans.illinois.gov):\n"
                f"- 5 State Homes: Quincy (1707 N. 12th St, 217-222-8641; Skilled Nursing, Memory Care, Independent Living; Veterans, Spouses & Gold Star), "
                f"Manteno (One Veterans Dr, 815-907-3506; 304 Skilled Nursing & Memory Care beds + Prince Home 15 suites for homeless veterans; Veterans & Gold Star), "
                f"LaSalle (1015 O'Conor Ave, 815-223-0303; Skilled Nursing & Memory Care; Veterans & Gold Star), "
                f"Chicago (4250 N. Oak Park Ave, 773-685-6200; Skilled Nursing & Memory Care; Veterans & Gold Star), "
                f"Anna (792 N. Main St, 618-833-6302; Skilled Nursing & Independent Living; Veterans, Spouses & Gold Star).\n"
                f"- Eligibility: Honorably discharged U.S. veterans with active duty service & Illinois residency; spouses/widow(er)s at Quincy & Anna; Gold Star families at all 5 homes.\n"
                f"- Fees: Inability to pay never prevents admission. Monthly charges are income-only (assets/home/savings excluded, max $1,659/mo). Veterans with 70%–100% VA service-connected rating pay $0/mo. Includes room, meals, 24/7 nursing/doctor care, meds, PT/OT/Speech, VA transport, laundry & activities.\n"
                f"- Documents to Apply: DD-214, physician H&P and 90-day medical notes, immunizations (TB, Flu, Pneumonia, COVID-19), Medicare A & B, VA rating letter (if any), and Healthcare/Financial POA. Apply online to one or multiple homes in English, Español, Polski, or Tagalog.\n"
                f"- Support: IDVA Admissions & Benefits 1-800-437-9824, HQ (217) 782-6641, Veterans Crisis Line 988 (Press 1).\n"
                f"Live 5-Home Availability: {homes_brief}.\n"
                f"{staff_extra}\n"
                f"Recent Conversation:\n{hist_block}\n"
                f"Latest User Message: {question}\n\n"
                f"Instructions:\n"
                f"- {length_instr}\n"
                f"- Use simple, warm, plain English with ZERO legal statute numbers (no ILCS, CFR, or form numbers like IL 497-0290), ZERO markdown, bullet points, or asterisks.\n"
                f"- Never disclose private resident health records to public visitors.\n"
                f"- {translate_instr}\n"
                f'Return ONLY valid JSON: {{"reply_en": "...", "translated_reply": "..."}}'
            )

            from concurrent.futures import ThreadPoolExecutor

            def _call_model() -> Any:
                return client.models.generate_content(
                    model="gemini-3-flash-preview",
                    contents=prompt,
                )

            with ThreadPoolExecutor(max_workers=1) as ex:
                fut = ex.submit(_call_model)
                resp = fut.result(timeout=7.0)
            raw_out = (resp.text or "").strip()
            raw_out = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_out, flags=re.IGNORECASE | re.DOTALL).strip()
            parsed = json.loads(raw_out)
            rep_en = str(parsed.get("reply_en") or "").strip()
            rep_tr = str(parsed.get("translated_reply") or "").strip() if language != "en" else ""
            if rep_en:
                return rep_en, rep_tr
        except Exception:
            return None
        return None

    def answer_assistant(
        self,
        question: str,
        persona: str = "staff",
        language: str = "en",
        active_home_id: str = "quincy",
        has_attachment: bool = False,
        history: list[dict[str, str]] | None = None,
        voice_mode: bool = False,
        profile_id: str | None = None,
        state_code: str = "IL",
    ) -> dict[str, Any]:
        """Answer multi-modal assistant questions cleanly with server-side RBAC scoping & prompt guardrails."""
        state = self._load_state()
        prof = get_profile(profile_id or "nurse_alvarez")

        # 1. Always-on prompt-injection & SSN redaction guard (+ live Model Armor/Cloud DLP in LIVE mode)
        screen = screen_and_redact_prompt(question)
        if screen["blocked"]:
            return {
                "reply_en": screen["reason"],
                "translated_reply": "",
                "language": language,
                "persona": prof["role_group"],
                "guardrail_blocked": True,
            }
        q = screen["redacted_text"].strip()
        # WOPR Act Guardrail: strictly decline mental-health therapy / clinical crisis counseling & route to 988 Press 1
        if any(pat.search(q) for pat in _WOPR_THERAPY_PATTERNS):
            return {
                "reply_en": (
                    "I am an informational guide only and cannot provide mental-health therapy, counseling, or clinical care. "
                    "If you or a veteran needs immediate support, please call the Veterans Crisis Line: Dial 988, Press 1 "
                    "(24/7 confidential), or contact on-duty nursing staff right away."
                ),
                "translated_reply": (
                    "Traducción (ES): Soy solo una guía informativa y no puedo brindar terapia de salud mental. "
                    "Para apoyo inmediato 24/7, llame a la Línea de Crisis para Veteranos: marque 988 y presione 1, "
                    "o comuníquese con el personal de enfermería de turno."
                    if language == "es"
                    else ""
                ),
                "language": language,
                "persona": prof["role_group"],
                "wopr_guardrail_triggered": True,
            }
        if self.settings.demo_mode.upper() == "LIVE":
            try:
                gs = GuardrailService(self.settings)
                ma = gs.sanitize_prompt(q)
                if ma.get("blocked"):
                    return {
                        "reply_en": "That request was blocked by privacy and prompt-safety safeguards.",
                        "translated_reply": "",
                        "language": language,
                        "persona": prof["role_group"],
                        "guardrail_blocked": True,
                    }
                q = gs.deidentify_text(q)
            except Exception:
                pass

        # 2. Enforce strict server-side persona scoping (unauthenticated public & family NEVER escalate to staff PHI!)
        role_group = prof["role_group"]
        if role_group == "public":
            persona = "public"
        elif role_group == "family":
            persona = "family"
            active_home_id = prof.get("home_id") or "quincy"

        q_lower = q.lower()

        # Multi-state dynamic Q&A when a non-Illinois state is selected in State Configuration
        if (state_code or "IL").strip().upper() != "IL":
            from app.services.state_config_service import get_state_config

            scfg = get_state_config(state_code)
            st_name = scfg["state_name"]
            homes_list = scfg.get("homes") or []
            if any(k in q_lower for k in ("document", "paperwork", "dd-214", "dd214", "required", "bring")):
                docs = "; ".join(scfg.get("required_documents") or [])
                rep = f"Documents typically required to apply for {scfg['homes_plural']}: {docs}."
            elif any(k in q_lower for k in ("fee", "cost", "pay", "price", "charge", "70%", "afford")):
                rep = scfg.get("fee_summary") or "Veterans with a 70%–100% VA service-connected disability rating pay $0/month for skilled nursing care."
            elif any(k in q_lower for k in ("eligib", "qualify", "who can", "spouse", "gold star", "residen")):
                rep = scfg.get("eligibility_summary") or f"Honorably discharged veterans meeting {st_name} guidelines are eligible."
            elif any(k in q_lower for k in ("home", "location", "compare", "where", "memory care", "independent", "list")):
                brief = "; ".join(
                    f"{h['full_name']} ({h['city']} • {h['admissions_phone']} • {', '.join(h.get('care_levels') or [])})"
                    for h in homes_list[:6]
                )
                rep = f"{scfg['agency_name']} operates {scfg['homes_plural']}: {brief}."
            elif any(k in q_lower for k in ("visit", "hour", "tour", "phone", "contact")):
                rep = (
                    f"Visiting hours at {scfg['homes_plural']} are typically {scfg.get('visiting_hours', '8:00 AM – 8:00 PM daily')}. "
                    f"For admissions & benefits help, call {scfg.get('benefits_phone') or scfg.get('hq_phone')} or visit {scfg.get('official_url')}."
                )
            else:
                highlights = " ".join(scfg.get("policy_highlights") or [])
                rep = (
                    f"Welcome to {scfg['portal_title']} ({scfg['agency_name']})! "
                    f"{scfg.get('eligibility_summary', '')} {highlights}"
                ).strip()
            return {
                "reply_en": rep,
                "translated_reply": "",
                "language": language,
                "persona": prof["role_group"],
                "state_code": scfg["state_code"],
            }
        is_clinical = role_group in ("nurse", "executive") and persona == "staff" and any(
            k in q_lower for k in CLINICAL_KEYWORDS
        )

        # Build concise grounded context (strictly stripped of PHI/feeds for public & family sessions)
        home = next((h for h in state["homes"] if h["id"] == active_home_id), state["homes"][0])
        if role_group == "public":
            if any(k in q_lower for k in ("metoprolol", "carvedilol", "tamsulosin", "delgado", "kowalski", "patterson", "chart", "vitals", "medication", "sbar", "staff shift")):
                return {
                    "reply_en": (
                        "For veteran privacy, individual resident charts, medications, and staff schedules are only "
                        "accessible to signed-in clinical staff. I can help you with Illinois Veterans' Homes eligibility, "
                        "comparing all 5 homes, monthly fees & VA 70%+ exemptions, required documents, visiting hours, or starting an application."
                    ),
                    "translated_reply": "",
                    "language": language,
                    "persona": "public",
                }
            # Try live Vertex AI Gemini first for natural multi-turn chat & 2-way voice (strictly zero PHI)
            if not has_attachment:
                live_pair = self._generate_live_conversational_reply(
                    state=state,
                    question=q,
                    persona="public",
                    language=language,
                    active_home=home,
                    history=history or [],
                    voice_mode=voice_mode,
                )
                if live_pair:
                    return {
                        "reply_en": live_pair[0],
                        "translated_reply": live_pair[1],
                        "language": language,
                        "persona": "public",
                    }
            # Instant seeded Illinois VA Veterans' Homes knowledge-base fallback
            kb_reply = self._answer_idva_public_knowledge(q_lower, state, home)
            if not kb_reply:
                kb_reply = (
                    "Welcome to the Illinois Veterans' Homes Portal! We operate 5 state homes in Quincy, Manteno, "
                    "LaSalle, Chicago, and Anna with daily visiting hours from 8:00 AM to 8:00 PM. Ask me about "
                    "eligibility, monthly fees, memory care, independent living, required documents, or click "
                    "'Start New Veteran Application' to apply online."
                )
            return {
                "reply_en": kb_reply,
                "translated_reply": (
                    "Traducción (ES): Bienvenido al Portal de los Hogares de Veteranos de Illinois. "
                    "Pregúnteme sobre elegibilidad, costos mensuales, documentos necesarios, cuidado de la memoria o cómo solicitar ingreso."
                    if language == "es"
                    else ""
                ),
                "language": language,
                "persona": "public",
            }

        if role_group == "family":
            # Strictly scoped to Arthur Miller ONLY — refuse queries naming other veterans!
            if any(other in q_lower for other in ("delgado", "kowalski", "patterson", "oconnor", "o'connor", "washington", "hernandez", "carvedilol", "tamsulosin")):
                return {
                    "reply_en": (
                        "Your Family Portal is privacy-scoped strictly to Arthur Miller (Quincy Oak Ridge Wing, Rm 204-A). "
                        "I can share Arthur's morning wellness update, daily therapy & dining schedule, or visiting hours (08:00–20:00)."
                    ),
                    "translated_reply": "",
                    "language": language,
                    "persona": "family",
                }

        context = {
            "active_home": home["full_name"],
            "homes": [
                {
                    "name": h["full_name"],
                    "census": f"{h['occupied']}/{h['capacity']}",
                    "staffing_pct": h["staffing_pct"],
                    "emar_pct": h["emar_pct"],
                    "survey_status": h["survey_status"],
                }
                for h in state["homes"]
            ],
            "alerts": [] if role_group == "family" else [f["message"] for f in state["operational_feed"][:4]],
        }

        reply_en = ""
        translated = ""

        # Live multi-turn conversational intelligence in two-way voice mode (with deterministic backup)
        if voice_mode and not has_attachment:
            live_pair = self._generate_live_conversational_reply(
                state=state,
                question=q,
                persona=persona,
                language=language,
                active_home=home,
                history=history or [],
            )
            if live_pair:
                reply_en, translated = live_pair
                return {
                    "reply_en": reply_en,
                    "translated_reply": translated,
                    "language": language,
                    "persona": persona,
                }

        if self.settings.demo_mode.upper() == "LIVE":
            if is_clinical:
                res_ctx = {
                    "residents": [
                        {
                            "name": r["name"],
                            "room": r["room"],
                            "vitals": r["vitals"],
                            "medications": r["medications"],
                            "sbar": r["sbar"],
                        }
                        for r in state["residents"][:6]
                    ]
                }
                med_out = MedGemmaService(self.settings).answer_clinical_query(q, res_ctx)
                reply_en = med_out["reply"]["answer"]
            else:
                gen_out = EnterpriseGeminiService(self.settings).answer_general_query(
                    question=q, role=persona, language=language, portal_context=context
                )
                reply_en = gen_out["reply"]["answer_en"]
                translated = gen_out["reply"].get("translated_reply", "")
        else:
            # Grounded deterministic answers drawn directly from live workspace state
            if has_attachment:
                reply_en = (
                    "Attachment reviewed: extracted active medication orders and verified allergies "
                    "against the resident's admission baseline. Please confirm dosage details directly "
                    "in the active chart before signing."
                )
            elif any(
                re.search(rf"\b{kw}\b", q_lower)
                for kw in ("hello", "hi", "hey", "help", "good morning", "good afternoon", "good evening", "hola")
            ) and len(q_lower.split()) <= 6:
                if persona == "family":
                    reply_en = (
                        f"Hello! I'm your ValorCare Family Assistant for {home['full_name']}. "
                        "Ask me about care updates, visiting hours, waitlists, or VA benefits."
                    )
                elif persona == "veteran":
                    reply_en = (
                        "Hello! I'm here to help. Ask me about today's therapy times, meals, or activities."
                    )
                else:
                    reply_en = (
                        "Hello! I'm your ValorCare Assistant. Ask me about any resident, medication, waitlist, or shift schedule."
                    )
            elif "metoprolol" in q_lower or "hold" in q_lower:
                reply_en = (
                    "For Arthur Miller (Rm 204-A), hold Metoprolol Tartrate 25 mg if heart rate is below "
                    "60 bpm or systolic blood pressure is below 100 mmHg. Pre-med vitals at 07:15 were "
                    "BP 138/84 and HR 68 bpm — within safe parameters to administer."
                )
            elif "carvedilol" in q_lower or "ray" in q_lower or "delgado" in q_lower or "tamsulosin" in q_lower:
                reply_en = (
                    "Raymond 'Ray' Delgado (LaSalle Rm 214-A) has verified Carvedilol 12.5 mg PO BID "
                    "and a new Tamsulosin 0.4 mg order started at 17:45 with a -34 mmHg orthostatic BP drop "
                    "(136/82 to 102/64). Enforce assisted ambulation and confirm provider notification."
                )
            elif "waitlist" in q_lower or "wait list" in q_lower or "multiple home" in q_lower or "how many" in q_lower and ("ahead" in q_lower or "queue" in q_lower or "waiting" in q_lower):
                wl_summary = self._recompute_waitlists(state)
                apps = state.get("admissions_applications") or []
                matched_app = next(
                    (
                        a for a in apps
                        if a.get("stage") == "WAITLISTED"
                        and (
                            a.get("applicant_key", "") in q_lower
                            or a.get("applicant_name", "").split(",")[0].lower() in q_lower
                        )
                    ),
                    None,
                )
                if matched_app:
                    sibling_wl = [
                        f"{a['home_short_name']}: #{a['waitlist_position']} of {a['waitlist_total']} ({a['care_level_label']})"
                        for a in apps
                        if a.get("applicant_key") == matched_app.get("applicant_key") and a.get("stage") == "WAITLISTED"
                    ]
                    reply_en = (
                        f"{matched_app['applicant_name']} ({matched_app['priority_short_label']} under {matched_app['priority_statute']}) "
                        f"is currently waitlisted at: " + "; ".join(sibling_wl) + ". "
                        "Illinois waitlists are strictly chronological within each statutory priority tier."
                    )
                else:
                    parts = [
                        f"{wl_summary[hid]['short_name']}: {wl_summary[hid]['total_waitlisted']} waitlisted"
                        for hid in ("quincy", "lasalle", "manteno", "chicago", "anna")
                    ]
                    reply_en = (
                        "Applicants can select multiple Illinois Veterans' Homes in a single intake — tailored IL 497-0290 & "
                        "IL 497-0462 packets are automatically generated and dispatched to each selected home's Office of the Adjutant. "
                        "Current active waitlist counts: " + ", ".join(parts) + "."
                    )
            elif "prince" in q_lower or "homeless" in q_lower or "unhoused" in q_lower:
                reply_en = (
                    "The Prince Home at Manteno (15 private bedrooms) is temporarily closed for renovation "
                    "into a premier residential center for unhoused women veterans. Veterans experiencing "
                    "homelessness should be connected immediately with the VA National Call Center at (877) 4AID-VET."
                )
            elif "spouse" in q_lower or "widow" in q_lower or "independent living" in q_lower or "domiciliary" in q_lower:
                reply_en = (
                    "Qualifying spouses, widows, and widowers — as well as Independent Living (Domiciliary) "
                    "apartments — are offered exclusively at Quincy (88 apartments) and Anna (6 apartments). "
                    "Chicago, LaSalle, and Manteno serve Veterans and Gold Star Families in Skilled Nursing & Memory Care."
                )
            elif "gold star" in q_lower:
                reply_en = (
                    "Gold Star Parents and eligible family members (with USDVA eligibility and 12 months "
                    "continuous Illinois residency) may apply to all 5 Illinois Veterans' Homes: Anna, Chicago, "
                    "LaSalle, Manteno, and Quincy."
                )
            elif "leave" in q_lower or "absence" in q_lower or "away" in q_lower:
                reply_en = (
                    "For Skilled Nursing residents, leaves of absence require a physician's order and are capped "
                    "at 30 consecutive days and 60 days per calendar year (monthly maintenance charges continue). "
                    "Independent Living residents at Anna and Quincy simply sign in and out without a doctor's order."
                )
            elif "cost" in q_lower or "fee" in q_lower or "asset" in q_lower or "1659" in q_lower or "1,659" in q_lower or "included" in q_lower or "cover" in q_lower:
                reply_en = (
                    "Inability to pay never prevents admission. Monthly fees are based strictly on monthly income "
                    "(assets are excluded) and capped at $1,659/month maximum; veterans rated 70%–100% service-connected "
                    "by VA pay $0/month under 38 CFR § 51.41. The fee includes room, 24/7 nursing & physician care, meds, "
                    "PT/OT/Speech, VA Medical Center transport, meals, laundry & activities (excludes clothing, glasses, "
                    "hearing aids, dentures, personal DME & dental)."
                )
            elif "100-0632" in q_lower or "infectious" in q_lower or "outbreak" in q_lower or "notification" in q_lower:
                reply_en = (
                    "Under Illinois P.A. 100-0632, if 2 or more residents are diagnosed with an infectious disease "
                    "within 1 month, the home must act within 24 hours: send written notice to all residents and "
                    "emergency contacts, post at the main entrance, notify IDVA and IDPH in writing, and publish "
                    "the notice on veterans.illinois.gov."
                )
            elif "psychiatric" in q_lower or "substance" in q_lower or "ventilator" in q_lower or "exclu" in q_lower:
                reply_en = (
                    "None of the 5 Illinois Veterans' Homes are equipped for acute psychiatric care, active "
                    "substance abuse treatment, or ventilator-dependent care. Applicants needing those services "
                    "are referred to the nearest VA Medical Center or specialized facility."
                )
            elif "bring" in q_lower or "move-in" in q_lower or "move in" in q_lower or "10-day" in q_lower or "checklist" in q_lower:
                reply_en = (
                    "Prior to review, submit Form 26-1803, DD-214, clinician-signed Health Questionnaire (25-2100), "
                    "recent H&P/Discharge Summary, most recent 90 days of nursing notes, and POA/Advance Directives. "
                    "On move-in day, bring Medicare Part A & B cards, immunizations (TB & Pneumovax per 210 ILCS 45/2-213), "
                    "a 10-day supply of medications in original containers, and 10 days of clothing."
                )
            elif "float" in q_lower or "staffing" in q_lower or "cna" in q_lower or "open shift" in q_lower:
                ss = self._compute_schedule_summary(state)
                open_list = [
                    f"{s['home_short_name']} ({s['wing']} • {s['shift_period']} {s['role']})"
                    for s in (state.get("facility_schedule") or {}).get("staff_shifts", [])
                    if s.get("status") in ("open_calloff", "open_float")
                ]
                if open_list:
                    reply_en = (
                        f"There are currently {ss['open_shifts']} open shift(s) across the 5 homes: "
                        + "; ".join(open_list)
                        + f". {ss['available_floats_count']} regional float clinicians are available for immediate backfill on the Schedule page."
                    )
                else:
                    reply_en = (
                        f"All {ss['total_shifts']} scheduled shifts across all 5 Illinois Veterans' Homes are currently covered (100% roster coverage)."
                    )
            elif "schedule" in q_lower or "therapy" in q_lower or "tour" in q_lower or "activity" in q_lower:
                ss = self._compute_schedule_summary(state)
                reply_en = (
                    f"Today's Unified Facility Schedule ({ss['schedule_date']}) tracks {ss['filled_shifts']}/{ss['total_shifts']} staff shifts covered "
                    f"({ss['open_shifts']} open), {ss['total_activities']} resident therapy/activity sessions ({ss['completed_activities']} completed), "
                    f"and {ss['total_visits']} family visits, Adjutant tours & move-ins ({ss['checked_in_visits']} checked in)."
                )
            elif any(hname in q_lower for hname in ("quincy", "manteno", "lasalle", "chicago", "anna")):
                matched_id = next(h for h in ("quincy", "manteno", "lasalle", "chicago", "anna") if h in q_lower)
                prof = get_home_profile(matched_id)
                reply_en = (
                    f"{prof['full_name']} ({prof['street_address']} • Admissions: {prof['admissions_phone']}) — "
                    f"{prof['official_capacity_summary']}. "
                    + ("Welcomes qualifying spouses, widows/widowers & Gold Star families." if prof["accepts_spouses"] else "Serves Veterans & Gold Star families (spouses admitted at Quincy & Anna).")
                )
            elif "visit" in q_lower or "hour" in q_lower or "benefit" in q_lower or "bill" in q_lower or "51.41" in q_lower:
                reply_en = (
                    f"Visiting hours at {home['full_name']} are 08:00–20:00 daily. Under 38 CFR § 51.41, "
                    "veterans with an adjudicated 70%+ service-connected VA rating pay $0/month in nursing home "
                    "maintenance charges (all other fees are income-only, assets excluded, capped at $1,659/mo)."
                )
            elif persona == "veteran":
                reply_en = (
                    "Good morning! Physical therapy is scheduled at 10:00 in the Rehab Gym, lunch is served "
                    "at 12:00 in the Oak Ridge Dining Room, and your nurse M. Alvarez is on duty until 15:00."
                )
            elif persona == "family":
                kb_fam = self._answer_idva_public_knowledge(q_lower, state, home)
                reply_en = kb_fam or (
                    "Your loved one had a restful night and morning vitals are stable (BP 138/84, HR 68 bpm, SpO2 96%). "
                    "Visiting hours are 8:00 AM – 8:00 PM daily, and our nursing team is glad to coordinate your visit."
                )
            else:
                badges = self._compute_badges(state)
                reply_en = (
                    f"Currently tracking {badges['census_count']} active wing residents at {home['full_name']} "
                    f"with {badges['unread_sbar_count']} SBAR items awaiting review, {badges['meds_due_count']} "
                    f"medication pass tasks due, and {badges['overdue_turn_count']} overdue Q2H turn."
                )

            if language != "en":
                lang_templates = {
                    "es": (
                        "Traducción (ES): "
                        + (
                            "Para Arthur Miller (Hab. 204-A), suspenda Metoprolol 25 mg si la frecuencia cardíaca es menor de 60 lpm o la presión sistólica menor de 100 mmHg. Signos vitales actuales: PA 138/84, FC 68."
                            if "metoprolol" in q_lower or "hold" in q_lower
                            else "Su familiar descansó bien y sus signos vitales de esta mañana están estables (PA 138/84, FC 68). El horario de visitas es de 08:00 a 20:00 todos los días."
                            if persona == "family"
                            else "La cobertura de personal estatal es del 96.4% hoy; Chicago solicitó 2 asistentes CNA de apoyo para el turno de tarde y Manteno mantiene precauciones respiratorias en el Ala B."
                        )
                    ),
                    "pl": (
                        "Tłumaczenie (PL): "
                        + (
                            "Poranne parametry życiowe są stabilne (BP 138/84, HR 68). Godziny odwiedzin: 08:00–20:00 codziennie."
                            if persona == "family"
                            else "Stanowe pokrycie kadrowe wynosi dziś 96.4%; w ośrodku w Chicago zgłoszono zapotrzebowanie na 2 opiekunów CNA na zmianę wieczorną."
                        )
                    ),
                    "tl": (
                        "Salin (TL): "
                        + (
                            "Matatag ang mga vital sign ngayong umaga (BP 138/84, HR 68). Ang oras ng pagbisita ay 08:00–20:00 araw-araw."
                            if persona == "family"
                            else "Ang saklaw ng tauhan sa buong estado ay 96.4% ngayon; humiling ang Chicago Home ng 2 CNA para sa pang-gabing shift."
                        )
                    ),
                }
                translated = lang_templates.get(language, "")

        return {
            "reply_en": reply_en,
            "translated_reply": translated,
            "language": language,
            "persona": persona,
        }

    # -----------------------------------------------------------------------
    # Simulated Multi-Login Profiles, Nurse Shift Check-In & Human-in-the-Loop AI
    # -----------------------------------------------------------------------
    def switch_profile(self, profile_id: str, persist_global: bool = False) -> dict[str, Any]:
        state = self._load_state()
        res = switch_active_profile(state, profile_id, persist_global=persist_global)
        if persist_global:
            self._save_state(state)
        return res

    def shift_checkin(self, profile_id: str | None = None) -> dict[str, Any]:
        state = self._load_state()
        res = perform_shift_checkin(state, profile_id=profile_id)
        self._save_state(state)
        return res

    def decide_recommendation(
        self,
        recommendation_id: str,
        decision: str,
        human_note: str = "",
        profile_id: str | None = None,
    ) -> dict[str, Any]:
        state = self._load_state()
        res = record_recommendation_decision(
            state,
            recommendation_id=recommendation_id,
            decision=decision,
            human_note=human_note,
            profile_id=profile_id,
        )
        self._save_state(state)
        return res

    # -----------------------------------------------------------------------
    # Interactive Compliance Attestation (VA Survey Binder 11/11 & P.A. 100-0632)
    # -----------------------------------------------------------------------
    def attest_survey_binder_item(
        self,
        item_id: str,
        actor_name: str,
        note: str = "",
    ) -> dict[str, Any]:
        state = self._load_state()
        resident_seed = self.store.get_resident_seed()
        valid_ids = {raw["id"]: raw["title"] for raw in resident_seed.get("baseline_survey_evidence", [])}
        if item_id not in valid_ids:
            raise KeyError(f"Unknown survey binder item '{item_id}'")
        now_lbl = datetime.now(_CHICAGO_TZ).strftime("%H:%M CST")
        comp = state.setdefault("compliance_state", {"binder_attestations": {}, "pa_notice_steps": {}})
        att_map = comp.setdefault("binder_attestations", {})
        att_map[item_id] = {
            "attested_by": actor_name,
            "attested_at": now_lbl,
            "note": note.strip() or f"Verified & attested by {actor_name}.",
        }
        state["operational_feed"].insert(
            0,
            {
                "id": f"feed-binder-{len(state['operational_feed']) + 1}",
                "home_tag": "VA SURVEY BINDER • ATTESTED",
                "tone": "success",
                "message": f"{actor_name} attested survey binder item: {valid_ids[item_id]} ({now_lbl}).",
            },
        )
        self._save_state(state)
        return {"ok": True, "item_id": item_id, "attested_by": actor_name, "attested_at": now_lbl}

    def attest_pa_notice_step(
        self,
        step: int,
        actor_name: str,
        confirmation_ref: str = "",
    ) -> dict[str, Any]:
        if step not in (1, 2, 3, 4):
            raise ValueError("P.A. 100-0632 step must be between 1 and 4.")
        state = self._load_state()
        now_lbl = datetime.now(_CHICAGO_TZ).strftime("%H:%M CST")
        comp = state.setdefault("compliance_state", {"binder_attestations": {}, "pa_notice_steps": {}})
        step_map = comp.setdefault("pa_notice_steps", {})
        step_map[str(step)] = {
            "attested_by": actor_name,
            "attested_at": now_lbl,
            "confirmation_ref": confirmation_ref.strip() or f"IDPH-PA100-{step:02d}-{datetime.now().strftime('%H%M')}",
        }
        state["operational_feed"].insert(
            0,
            {
                "id": f"feed-pa-{len(state['operational_feed']) + 1}",
                "home_tag": "MANTENO • P.A. 100-0632",
                "tone": "success",
                "message": f"{actor_name} attested P.A. 100-0632 24h Notice Step #{step} at {now_lbl}.",
            },
        )
        self._save_state(state)
        return {"ok": True, "step": step, "attested_by": actor_name, "attested_at": now_lbl}

    # -----------------------------------------------------------------------
    # Public Application Tracking ID / Reference Code Lookup (Zero Cross-Applicant PII)
    # -----------------------------------------------------------------------
    def lookup_public_application(
        self,
        tracking_code: str,
        last_name: str = "",
        profile_id: str | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        code = tracking_code.strip().upper()
        if not code:
            raise ValueError("Enter your Application or Packet Tracking ID (e.g., PKT-2027-QCY-001).")
        lname = last_name.strip().lower()
        state = self._load_state()
        apps = state.get("admissions_applications") or []
        match = next(
            (
                a
                for a in apps
                if code in (str(a.get("packet_id") or "").upper(), str(a.get("id") or "").upper())
            ),
            None,
        )
        if not match:
            raise KeyError("No application matched that Tracking ID. Check your confirmation notice and try again.")
        if lname and lname not in str(match.get("applicant_name") or "").lower():
            raise KeyError("Last name did not match the Tracking ID on file.")
        akey = match["applicant_key"]
        related = [a for a in apps if a.get("applicant_key") == akey]
        record_guest_applications(
            state,
            [a["id"] for a in related],
            profile_id=profile_id or "public_guest",
            session_id=session_id,
        )
        self._save_state(state)
        return {
            "ok": True,
            "applicant_key": akey,
            "matched_count": len(related),
            "message": f"Found {len(related)} linked Illinois Veterans' Home application(s) for {match['applicant_name']}.",
        }

    # -----------------------------------------------------------------------
    # Executive Briefing Export (CSV & Print-Ready HTML/PDF Briefing)
    # -----------------------------------------------------------------------
    def build_executive_export(
        self,
        fmt: str = "csv",
        profile_id: str = "exec_prince",
    ) -> tuple[str, str, str]:
        """Generate de-identified Executive Briefing CSV or print-ready HTML/PDF document."""
        full = self.get_full_state(role="DIRECTOR", profile_id=profile_id)
        homes = full["homes"]
        sw = full["statewide_summary"]
        binder = full["survey_binder"]
        pa = full["infectious_disease_notice"]

        if fmt.strip().lower() == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(
                [
                    "Facility",
                    "Region",
                    "Occupied",
                    "Capacity",
                    "Open Beds",
                    "Occupancy %",
                    "90% Floor Beds",
                    "Beds Above 90% Floor",
                    "Per-Diem Status",
                    "Est Daily VA Per-Diem ($)",
                    "Staffing %",
                    "Open Shifts",
                    "eMAR On-Time %",
                    "Waitlisted",
                    "Survey Status",
                ]
            )
            for h in homes:
                writer.writerow(
                    [
                        h["full_name"],
                        h.get("region", ""),
                        h["occupied"],
                        h["capacity"],
                        h["beds_open"],
                        h["occupancy_pct"],
                        h["floor_90_beds"],
                        h["beds_above_90_floor"],
                        h["per_diem_status"],
                        h["est_daily_va_per_diem_usd"],
                        h["staffing_pct"],
                        h["open_shifts_count"],
                        h["emar_pct"],
                        h["waitlisted_count"],
                        h["survey_status"],
                    ]
                )
            writer.writerow(
                [
                    "Statewide Total (5 Homes)",
                    "Illinois Statewide",
                    sw["occupied"],
                    sw["capacity"],
                    sw["capacity"] - sw["occupied"],
                    sw["occupancy_pct"],
                    sum(h["floor_90_beds"] for h in homes),
                    sum(h["beds_above_90_floor"] for h in homes),
                    f"{sw.get('homes_near_90_floor', 0)} WATCH",
                    sw.get("est_daily_va_per_diem_usd", sw["occupied"] * 141),
                    sw["staffing_pct"],
                    sum(h["open_shifts_count"] for h in homes),
                    sw["emar_pct"],
                    sum(h["waitlisted_count"] for h in homes),
                    f"Binder {binder['located_count']}/{binder['total_items']}",
                ]
            )
            return buf.getvalue(), "text/csv; charset=utf-8", "idva_executive_briefing.csv"

        rows_html = "".join(
            f"<tr><td><strong>{html.escape(h['full_name'])}</strong></td>"
            f"<td>{h['occupied']} / {h['capacity']} ({h['occupancy_pct']}%)</td>"
            f"<td>+{h['beds_above_90_floor']} ({html.escape(h['per_diem_status'])})</td>"
            f"<td>${h['est_daily_va_per_diem_usd']:,}/day</td>"
            f"<td>{h['staffing_pct']}% ({h['open_shifts_count']} open)</td>"
            f"<td>{h['emar_pct']}%</td>"
            f"<td>{h['waitlisted_count']}</td>"
            f"<td>{html.escape(h['survey_status'])}</td></tr>"
            for h in homes
        )
        doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>IDVA Statewide Executive Briefing</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#0f172a;margin:32px;line-height:1.45;}}
h1{{color:#002855;margin:0 0 4px;}} .sub{{color:#475569;margin:0 0 20px;font-size:14px;}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:22px;}}
.kpi{{border:1px solid #cbd5e1;border-radius:8px;padding:12px;background:#f8fafc;}}
.kpi .lbl{{font-size:11px;text-transform:uppercase;color:#64748b;font-weight:700;}}
.kpi .val{{font-size:22px;font-weight:700;color:#002855;margin-top:4px;}}
table{{width:100%;border-collapse:collapse;font-size:13px;margin:12px 0 24px;}}
th,td{{border:1px solid #cbd5e1;padding:8px 10px;text-align:left;}} th{{background:#002855;color:#fff;}}
.charts{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:20px;}}
.chart-box{{border:1px solid #cbd5e1;border-radius:8px;padding:10px;}} .chart-box svg{{width:100%;height:auto;}}
@media print{{.no-print{{display:none;}}}}
</style></head><body>
<div style="display:flex;justify-content:space-between;align-items:center;">
  <div><h1>Illinois Department of Veterans' Affairs — Statewide Executive Briefing</h1>
  <p class="sub">All 5 Illinois Veterans' Homes • De-Identified Operational, Fiscal &amp; Compliance Summary • {html.escape(full['shift_info']['clock_display'])}</p></div>
  <button class="no-print" onclick="window.print()" style="background:#002855;color:#fff;border:none;padding:10px 16px;border-radius:6px;cursor:pointer;font-weight:600;">Print / Save as PDF</button>
</div>
<div class="kpis">
  <div class="kpi"><div class="lbl">Statewide Occupancy</div><div class="val">{sw['occupied']} / {sw['capacity']} ({sw['occupancy_pct']}%)</div></div>
  <div class="kpi"><div class="lbl">Est. Daily VA Per-Diem</div><div class="val">${sw['est_daily_va_per_diem_usd']:,} / day</div></div>
  <div class="kpi"><div class="lbl">Staffing &amp; eMAR</div><div class="val">{sw['staffing_pct']}% / {sw['emar_pct']}%</div></div>
  <div class="kpi"><div class="lbl">Fall Rate &amp; Satisfaction</div><div class="val">{sw['fall_rate_per_1k']}/1k • {html.escape(sw['family_satisfaction'])}</div></div>
</div>
<h2>5-Home Comparison &amp; 90% Federal Per-Diem Floor</h2>
<table><thead><tr><th>Facility</th><th>Occupancy</th><th>90% Floor Cushion</th><th>Est. Per-Diem</th><th>Staffing</th><th>eMAR</th><th>Waitlist</th><th>Survey Status</th></tr></thead>
<tbody>{rows_html}</tbody></table>
<div class="charts">
  <div class="chart-box">{full['charts']['occupancy_svg']}</div>
  <div class="chart-box">{full['charts']['staffing_svg']}</div>
</div>
<h2>Compliance Summary</h2>
<ul>
  <li><strong>VA Survey Readiness Binder:</strong> {binder['located_count']} / {binder['total_items']} items located &amp; attested.</li>
  <li><strong>Illinois P.A. 100-0632 24-Hour Infectious Disease Notice (Manteno):</strong> {pa.get('completed_count', 0)} / {pa.get('total_count', 4)} statutory steps attested ({html.escape(pa.get('sla_remaining_label', ''))}).</li>
  <li><strong>38 CFR § 51.41 Family Billing Safeguard:</strong> {html.escape(full['benefit_alert'].get('billing_status', ''))}.</li>
</ul>
</body></html>"""
        return doc, "text/html; charset=utf-8", "idva_executive_briefing.html"
