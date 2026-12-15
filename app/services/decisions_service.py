"""Gemini Decisions API (gemini-decision-1, v1beta) advisory cross-check service.

Runs strictly on DLP-deidentified synthetic text and logs exact live `total_output_tokens`
from `response.usage`. Deterministic rules in `rules_engine.py` remain authoritative;
Decisions API provides calibrated P(true) advisory scores for clinician review.
"""

from __future__ import annotations

import re
import time
from typing import Any

from app.config import Settings
from app.models import NEWEST_MODEL_BADGE, TelemetryRecord

RAW_SSN_REGEX = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


class DecisionsService:
    """Wrapper for Google Gemini Decisions API (`gemini-decision-1` on `v1beta`)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any = None

    def _client_v1beta(self) -> Any:
        if self._client is None:
            if not self.settings.gemini_api_key:
                raise RuntimeError("GEMINI_API_KEY is not configured for Gemini Decisions API.")
            from google import genai

            self._client = genai.Client(
                api_key=self.settings.gemini_api_key,
                http_options={"api_version": "v1beta"},
            )
        return self._client

    @staticmethod
    def _assert_no_raw_ssn(text: str) -> None:
        if RAW_SSN_REGEX.search(text):
            raise ValueError(
                "Privacy invariant violation: raw SSN detected in payload destined for Gemini Decisions API. "
                "Run Cloud DLP deidentify_text() first."
            )

    def score_intake(self, redacted_discharge_text: str) -> dict[str, Any]:
        """Advisory cross-check on DLP-redacted hospital discharge text (Moment 02)."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("DecisionsService.score_intake requires DEMO_MODE=LIVE.")
        self._assert_no_raw_ssn(redacted_discharge_text)

        t0 = time.perf_counter()
        resp = self._client_v1beta().decisions.create(
            model=self.settings.decisions_model,
            input=redacted_discharge_text,
            questions={
                "carvedilol_dose_needs_scan_check": {
                    "type": "noul",
                    "instructions": (
                        "Does the discharge medication list show an unusual, smudged, or "
                        "potentially missing-decimal Carvedilol dose (e.g., 125 mg or '12 5 mg' "
                        "instead of typical 12.5 mg) that requires pharmacist/RN visual scan verification?"
                    ),
                },
                "fall_risk_context_present": {
                    "type": "noul",
                    "instructions": (
                        "Does the hospital course document a recent fall, orthostatic dizziness, "
                        "or memory-care transition need requiring immediate admission fall precautions?"
                    ),
                },
                "hearing_or_language_cue_present": {
                    "type": "noul",
                    "instructions": (
                        "Does the summary note hearing-aid needs or a family member who prefers Spanish?"
                    ),
                },
            },
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        scores = {k: round(float(v.noul), 4) for k, v in resp.answers.items()}
        usage_obj = getattr(resp, "usage", None)
        total_out_tokens = getattr(usage_obj, "total_output_tokens", None)

        return {
            "model": self.settings.decisions_model,
            "badge": NEWEST_MODEL_BADGE,
            "advisory_only": True,
            "scores": scores,
            "total_output_tokens": total_out_tokens,
            "telemetry": TelemetryRecord(
                service="Gemini Decisions API",
                model_or_api=self.settings.decisions_model,
                endpoint_region="generativelanguage.googleapis.com/v1beta",
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail="3 calibrated P(true) advisory checks (DLP-redacted input)",
                token_usage={"total_output_tokens": total_out_tokens},
            ).model_dump(),
        }

    def score_survey_binder(self, binder_summary_text: str) -> dict[str, Any]:
        """Advisory cross-check on the 11-item VA survey binder ledger (Moment 05)."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("DecisionsService.score_survey_binder requires DEMO_MODE=LIVE.")
        self._assert_no_raw_ssn(binder_summary_text)

        t0 = time.perf_counter()
        resp = self._client_v1beta().decisions.create(
            model=self.settings.decisions_model,
            input=binder_summary_text,
            questions={
                "core_clinical_evidence_located": {
                    "type": "noul",
                    "instructions": (
                        "Are admission med reconciliation, evening SBAR provider notification, "
                        "and weight-loss family outreach documented as LOCATED?"
                    ),
                },
                "pending_items_clearly_flagged": {
                    "type": "noul",
                    "instructions": (
                        "Are any remaining unsigned care-plan or MDS Section K items explicitly "
                        "marked PENDING rather than falsely certified complete?"
                    ),
                },
            },
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        scores = {k: round(float(v.noul), 4) for k, v in resp.answers.items()}
        usage_obj = getattr(resp, "usage", None)
        total_out_tokens = getattr(usage_obj, "total_output_tokens", None)

        return {
            "model": self.settings.decisions_model,
            "badge": NEWEST_MODEL_BADGE,
            "advisory_only": True,
            "scores": scores,
            "total_output_tokens": total_out_tokens,
            "telemetry": TelemetryRecord(
                service="Gemini Decisions API",
                model_or_api=self.settings.decisions_model,
                endpoint_region="generativelanguage.googleapis.com/v1beta",
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail="VA survey binder advisory cross-check",
                token_usage={"total_output_tokens": total_out_tokens},
            ).model_dump(),
        }
