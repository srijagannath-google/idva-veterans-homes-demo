"""Gemini Enterprise Agent Platform (formerly Vertex AI) GA text/JSON service.

Uses `genai.Client(enterprise=True, project=..., location="us")` with structured Pydantic
`response_schema` and model-default temperature (no hardcoded temperature=0.0).
"""

from __future__ import annotations

import json
import time
from typing import Any

from pydantic import BaseModel

from app.config import Settings
from app.models import SBARDraft, TelemetryRecord
from app.services.medgemma_service import MedGemmaService


class GeneralAssistantReply(BaseModel):
    answer_en: str
    translated_reply: str = ""
    language_code: str = "en"


class KnowMeExtraction(BaseModel):
    goes_by: str
    service_honor: str
    hearing_cue: str
    comfort_cue: str
    favorites: str
    language_cue: str


class BilingualCallSummary(BaseModel):
    summary_en: str
    summary_es: str
    follow_up_action: str
    disclaimer_en: str
    disclaimer_es: str


class PolicyComparison(BaseModel):
    key_difference_summary: str
    lasalle_highlights: list[str]
    manteno_highlights: list[str]
    harmonization_question_for_don: str


class EnterpriseGeminiService:
    """GA Gemini service running on Gemini Enterprise Agent Platform (`us` multi-region)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any = None

    def _client_enterprise(self) -> Any:
        if self._client is None:
            from google import genai

            self._client = genai.Client(
                enterprise=True,
                project=self.settings.gcp_project_id,
                location=self.settings.gcp_agent_platform_location,
            )
        return self._client

    def draft_sbar(
        self,
        transcript_text: str,
        emar_24h: list[dict[str, Any]],
        vitals_24h: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Delegate clinical SBAR Situation/Background structuring to MedGemma 2."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("EnterpriseGeminiService.draft_sbar requires DEMO_MODE=LIVE.")
        return MedGemmaService(self.settings).draft_clinical_sbar(
            transcript_text=transcript_text,
            emar_24h=emar_24h,
            vitals_24h=vitals_24h,
        )

    def answer_general_query(
        self,
        question: str,
        role: str,
        language: str,
        portal_context: dict[str, Any],
    ) -> dict[str, Any]:
        """Handle smaller general, operational, family, or veteran assistant queries via Gemini 3.8 Flash."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("EnterpriseGeminiService.answer_general_query requires DEMO_MODE=LIVE.")

        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "You are the ValorCare assistant for Illinois Veterans' Homes (Quincy, Manteno, LaSalle, "
            "Chicago, and Anna). Give a clear, warm, concise answer (2-4 sentences) grounded ONLY in "
            "the portal context provided. Never mention AI model names, technical services, or demo disclaimers.\n"
            f"USER ROLE: {role}\n"
            f"TARGET LANGUAGE CODE: {language}\n"
            "If TARGET LANGUAGE CODE is not 'en', also populate `translated_reply` in that language.\n\n"
            f"PORTAL CONTEXT:\n{json.dumps(portal_context, indent=2)}\n\n"
            f"QUESTION:\n{question}\n"
        )
        resp = self._client_enterprise().models.generate_content(
            model=self.settings.enterprise_gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeneralAssistantReply,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        reply = GeneralAssistantReply.model_validate_json(resp.text)
        return {
            "reply": reply.model_dump(),
            "telemetry": TelemetryRecord(
                service="Gemini Enterprise Agent Platform",
                model_or_api=self.settings.enterprise_gemini_model,
                endpoint_region=self.settings.gcp_agent_platform_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail=f"General portal assistant query ({role}, lang={language})",
            ).model_dump(),
        }

    def extract_know_me_card(self, translated_story_en: str) -> dict[str, Any]:
        """Structure Carmen's translated story into Ray's 'Know Me' dignity card."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("EnterpriseGeminiService.extract_know_me_card requires DEMO_MODE=LIVE.")

        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "Extract a concise, person-centered 'Know Me' care dignity card from this family story "
            "about an 83-year-old Illinois veteran. Preserve exact preferred name, hearing-aid side, "
            "touch comfort cue, favorite foods/music, and language comfort.\n\n"
            f"FAMILY STORY (ENGLISH TRANSLATION):\n{translated_story_en}\n"
        )
        resp = self._client_enterprise().models.generate_content(
            model=self.settings.enterprise_gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=KnowMeExtraction,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        card = KnowMeExtraction.model_validate_json(resp.text)
        return {
            "know_me_card": card.model_dump(),
            "telemetry": TelemetryRecord(
                service="Gemini Enterprise Agent Platform",
                model_or_api=self.settings.enterprise_gemini_model,
                endpoint_region=self.settings.gcp_agent_platform_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail="Structured 'Know Me' card extracted (requires bilingual reviewer + Carmen approval)",
            ).model_dump(),
        }

    def draft_bilingual_call_summary(self, call_turns: list[dict[str, str]]) -> dict[str, Any]:
        """Generate concise EN + ES family wellness call summary (non-clinical boundary noted)."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("EnterpriseGeminiService.draft_bilingual_call_summary requires DEMO_MODE=LIVE.")

        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "Summarize this warm, non-clinical wellness call between a LaSalle Veterans' Home nurse "
            "and veteran spouse Carmen Delgado in both English and Spanish. Include the exact comfort "
            "foods/visit timing Carmen shared and state clearly that qualified medical interpreters "
            "are used for clinical decisions and formal consent.\n\n"
            f"CALL TRANSCRIPT TURNS:\n{json.dumps(call_turns, indent=2)}\n"
        )
        resp = self._client_enterprise().models.generate_content(
            model=self.settings.enterprise_gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=BilingualCallSummary,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        summary = BilingualCallSummary.model_validate_json(resp.text)
        return {
            "summary": summary.model_dump(),
            "telemetry": TelemetryRecord(
                service="Gemini Enterprise Agent Platform",
                model_or_api=self.settings.enterprise_gemini_model,
                endpoint_region=self.settings.gcp_agent_platform_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail="Bilingual EN/ES call note drafted for nurse review",
            ).model_dump(),
        }

    def compare_policies(
        self, lasalle_sop: dict[str, Any], manteno_sop: dict[str, Any]
    ) -> dict[str, Any]:
        """Compare zero-PHI LaSalle vs Manteno memory-care SOP excerpts."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("EnterpriseGeminiService.compare_policies requires DEMO_MODE=LIVE.")

        from google.genai import types

        t0 = time.perf_counter()
        prompt = (
            "Compare these two illustrative zero-PHI Illinois Veterans' Homes memory-care SOPs "
            "(LaSalle vs. Manteno) clearly and concisely for a Director of Nursing.\n\n"
            f"LASALLE SOP:\n{json.dumps(lasalle_sop, indent=2)}\n\n"
            f"MANTENO SOP:\n{json.dumps(manteno_sop, indent=2)}\n"
        )
        resp = self._client_enterprise().models.generate_content(
            model=self.settings.enterprise_gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=PolicyComparison,
            ),
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        comp = PolicyComparison.model_validate_json(resp.text)
        return {
            "comparison": comp.model_dump(),
            "telemetry": TelemetryRecord(
                service="Gemini Enterprise Agent Platform",
                model_or_api=self.settings.enterprise_gemini_model,
                endpoint_region=self.settings.gcp_agent_platform_location,
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail="LaSalle vs Manteno SOP delta (Track A zero-PHI)",
            ).model_dump(),
        }
