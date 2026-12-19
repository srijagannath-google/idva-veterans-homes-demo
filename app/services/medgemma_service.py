"""MedGemma 2 clinical & medical AI service (`medgemma-2`).

Handles all clinical and medical intelligence workflows for Illinois Veterans' Homes:
  1. Medical document transcription & clinical extraction (transfer MARs, discharge faxes,
     cardiology consults, medication bottle photos — strictly excluding Page 3 POLST scans).
  2. Nurse bedside & shift-handoff clinical dictation transcription and structuring.
  3. Structured SBAR Situation/Background drafting (Assessment & Recommendation reserved for RNs).
  4. Bedside rounding vitals & care-action extraction from hands-free dictation.
  5. Clinical nursing Q&A (hold parameters, safety precautions, orthostatic fall watch).
"""

from __future__ import annotations

import json
import time
from typing import Any

from pydantic import BaseModel, Field

from app.config import Settings
from app.models import SBARDraft, TelemetryRecord


class MedicalDocumentExtraction(BaseModel):
    """Structured clinical and intake findings extracted from a medical or admission document."""

    document_summary: str
    veteran_name: str = ""
    dob: str = ""
    military_branch: str = ""
    service_era: str = ""
    discharge_character: str = ""
    il_residency_confirmed: bool = False
    poa_contact: str = ""
    va_rating_pct: int = 0
    medicare_ab_active: bool = False
    mobility_diet: str = ""
    recent_falls: str = ""
    extracted_medications: list[str] = Field(default_factory=list)
    extracted_diagnoses: list[str] = Field(default_factory=list)
    extracted_allergies: list[str] = Field(default_factory=list)
    safety_verification_notes: list[str] = Field(default_factory=list)


class ClinicalDictationResult(BaseModel):
    """Verbatim clinical dictation transcription and clinical cue extraction."""

    transcript: str
    clinical_observations: list[str] = Field(default_factory=list)
    safety_phrases_detected: list[str] = Field(default_factory=list)


class BedsideRoundingExtraction(BaseModel):
    """Structured vitals and bedside care actions extracted from rounding dictation."""

    bp: str = ""
    hr: str = ""
    spo2: str = ""
    pain: str = ""
    completed_care_chips: list[str] = Field(default_factory=list)
    clinical_note: str = ""


class ClinicalQueryReply(BaseModel):
    """Concise clinical response for nursing staff."""

    answer: str
    safety_reminders: list[str] = Field(default_factory=list)


class MedGemmaService:
    """MedGemma 2 clinical intelligence wrapper for medical documents, dictation, and SBAR."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any = None

    def _client_medgemma(self) -> Any:
        if self._client is None:
            from google import genai

            self._client = genai.Client(
                enterprise=True,
                project=self.settings.gcp_project_id,
                location=self.settings.medgemma_location,
            )
        return self._client

    def _require_live(self, op: str) -> None:
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError(f"MedGemmaService.{op} requires DEMO_MODE=LIVE.")

    def transcribe_medical_document(
        self,
        document_bytes: bytes,
        mime_type: str,
        filename: str = "medical_document",
    ) -> dict[str, Any]:
        """Transcribe and extract clinical orders/meds/allergies from a medical PDF or image."""
        self._require_live("transcribe_medical_document")
        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "You are a clinical medical document parser for Illinois Veterans' Homes.\n"
            "Transcribe and extract structured medications (with dose, route, frequency), diagnoses, "
            "allergies, and any unclear or smudged decimals requiring nurse/pharmacist visual verification.\n"
            "Never fabricate missing values and never process advance directive / POLST signature checkboxes."
        )
        resp = self._client_medgemma().models.generate_content(
            model=self.settings.medgemma_model,
            contents=[
                types.Part.from_bytes(data=document_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=MedicalDocumentExtraction,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        extracted = MedicalDocumentExtraction.model_validate_json(resp.text)
        return {
            "filename": filename,
            "extraction": extracted.model_dump(),
            "telemetry": TelemetryRecord(
                service="MedGemma Clinical Document Parser",
                model_or_api=self.settings.medgemma_model,
                endpoint_region=self.settings.medgemma_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail=f"Parsed medical document '{filename}'",
            ).model_dump(),
        }

    def transcribe_nurse_dictation(
        self,
        audio_bytes: bytes,
        mime_type: str = "audio/wav",
        context_label: str = "bedside_handoff",
    ) -> dict[str, Any]:
        """Transcribe bedside nurse voice dictation with clinical terminology preservation."""
        self._require_live("transcribe_nurse_dictation")
        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "Transcribe this clinical nurse dictation verbatim for an Illinois Veterans' Home chart. "
            "Preserve exact medication names, vital signs, doses, and safety observations "
            "(such as gait unsteadiness, orthostatic drops, swallowing precautions, or skin checks)."
        )
        resp = self._client_medgemma().models.generate_content(
            model=self.settings.medgemma_model,
            contents=[
                types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ClinicalDictationResult,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        parsed = ClinicalDictationResult.model_validate_json(resp.text)
        return {
            "transcript": parsed.transcript,
            "clinical_observations": parsed.clinical_observations,
            "safety_phrases_detected": parsed.safety_phrases_detected,
            "telemetry": TelemetryRecord(
                service="MedGemma Clinical Dictation",
                model_or_api=self.settings.medgemma_model,
                endpoint_region=self.settings.medgemma_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail=f"Transcribed clinical dictation ({context_label})",
            ).model_dump(),
        }

    def draft_clinical_sbar(
        self,
        transcript_text: str,
        emar_24h: list[dict[str, Any]],
        vitals_24h: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Structure RN dictation into SBAR Situation & Background while reserving A & R for the RN."""
        self._require_live("draft_clinical_sbar")
        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "You are a clinical nursing documentation assistant for Illinois Veterans' Homes.\n"
            "Draft ONLY the Situation and Background sections of an RN SBAR note from the "
            "transcript and 24-hour chart context below.\n"
            "CRITICAL SAFETY RULES:\n"
            "1. Preserve every fall-risk, pain, oxygenation, or mobility observation verbatim.\n"
            "2. Highlight any mismatch between the transcript and 24-hour eMAR orders or orthostatic BP.\n"
            "3. NEVER fabricate clinical Assessment or Recommendation — put short nurse-entry prompts "
            "in `assessment_prompt` and `recommendation_prompt`.\n\n"
            f"RN TRANSCRIPT:\n{transcript_text}\n\n"
            f"24-HOUR eMAR:\n{json.dumps(emar_24h, indent=2)}\n\n"
            f"24-HOUR VITALS:\n{json.dumps(vitals_24h, indent=2)}\n"
        )
        resp = self._client_medgemma().models.generate_content(
            model=self.settings.medgemma_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SBARDraft,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        draft = SBARDraft.model_validate_json(resp.text)
        return {
            "draft": draft.model_dump(),
            "telemetry": TelemetryRecord(
                service="MedGemma Clinical SBAR",
                model_or_api=self.settings.medgemma_model,
                endpoint_region=self.settings.medgemma_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail="Structured SBAR Situation/Background draft (A & R reserved for RN)",
            ).model_dump(),
        }

    def extract_bedside_rounding(self, transcript_text: str) -> dict[str, Any]:
        """Extract vitals (BP, HR, SpO2, Pain) and bedside care chips from nurse rounding dictation."""
        self._require_live("extract_bedside_rounding")
        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "Extract bedside vital signs (bp, hr, spo2, pain) and matching care checklist actions "
            "from this nurse rounding note. Eligible care actions: "
            "'Turned Left Side', 'Turned Right Side', 'Sacral Skin Intact', 'Fluid Intake +240 mL', "
            "'Call Light in Reach', 'Bed Low & Locked'.\n\n"
            f"BEDSIDE NOTE:\n{transcript_text}\n"
        )
        resp = self._client_medgemma().models.generate_content(
            model=self.settings.medgemma_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=BedsideRoundingExtraction,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        parsed = BedsideRoundingExtraction.model_validate_json(resp.text)
        return {
            "rounding": parsed.model_dump(),
            "telemetry": TelemetryRecord(
                service="MedGemma Bedside Rounding",
                model_or_api=self.settings.medgemma_model,
                endpoint_region=self.settings.medgemma_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail="Extracted vitals & bedside care actions",
            ).model_dump(),
        }

    def answer_clinical_query(
        self,
        question: str,
        resident_context: dict[str, Any],
    ) -> dict[str, Any]:
        """Answer nursing staff clinical questions (eMAR holds, precautions, SBAR details)."""
        self._require_live("answer_clinical_query")
        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "You are a concise clinical nursing reference assistant at an Illinois Veterans' Home.\n"
            "Answer the nurse's clinical question accurately using the active resident chart context below. "
            "Remind clinicians to verify orders directly in the active chart before administering medications.\n\n"
            f"RESIDENT CONTEXT:\n{json.dumps(resident_context, indent=2)}\n\n"
            f"NURSE QUESTION:\n{question}\n"
        )
        resp = self._client_medgemma().models.generate_content(
            model=self.settings.medgemma_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ClinicalQueryReply,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        parsed = ClinicalQueryReply.model_validate_json(resp.text)
        return {
            "reply": parsed.model_dump(),
            "telemetry": TelemetryRecord(
                service="MedGemma Clinical Assistant",
                model_or_api=self.settings.medgemma_model,
                endpoint_region=self.settings.medgemma_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail="Clinical nursing reference query",
            ).model_dump(),
        }
