"""Live Federal VA Sandbox Intake Orchestrator (Confirmation v1 + CCG Verification v2 + FHIR R4)."""

from __future__ import annotations

import asyncio
import re
from typing import Any

from app.config import Settings
from app.services.va_sandbox.ccg_oauth import fetch_ccg_access_token
from app.services.va_sandbox.client import VASandboxClient
from app.services.va_sandbox.fhir_service import VAFhirHealthService
from app.services.va_sandbox.models import (
    DemographicMatchV2Request,
    VeteranConfirmationRequest,
)
from app.services.va_sandbox.tier1_services import VeteranConfirmationService
from app.services.va_sandbox.tier2_services import ServiceHistoryEligibilityService

# Real Federal VA Lighthouse Sandbox synthetic test records (100% synthetic — zero real PII/PHI).
# Demo personas (such as "Raymond Smith" or "Hector Navarro") map transparently to VA's live
# synthetic sandbox test record so every upstream call hits https://sandbox-api.va.gov live.
_SANDBOX_SYNTHETIC_VA_USER: dict[str, str] = {
    "first_name": "Alfredo",
    "last_name": "Armstrong",
    "birth_date": "1993-06-08",
    "street_address_line1": "17020 Tortoise St",
    "city": "Round Rock",
    "state": "TX",
    "zipcode": "78664",
    "country": "USA",
    "fhir_icn": "32000225",
}

_KNOWN_DEMO_PERSONAS: dict[str, str] = {
    "raymond smith": "Raymond Smith",
    "ray smith": "Raymond Smith",
    "alfredo armstrong": "Alfredo Armstrong",
    "sheba harris": "Sheba Harris",
    "hector navarro": "Hector Navarro",
    "ray delgado": "Ray Delgado",
    "walter bennett": "Walter Bennett",
    "george sullivan": "George Sullivan",
    "patricia grant": "Patricia Grant",
    "frank kowalski": "Frank Kowalski",
    "rosa morales": "Rosa Morales",
}

_VOICE_FILLER_RE = re.compile(r",?\s*\b(?:u+h+|u+m+|e+r+m?|a+h+|h+m+m*|m+m+)\b,?", re.IGNORECASE)

_NAME_TRIGGER_PATTERNS = (
    re.compile(
        r"(?i:\b(?:my\s+(?:father|dad|mother|mom|husband|wife|veteran|parent)\s+(?:is|name\s+is)|"
        r"(?:the\s+)?(?:veteran|applicant|patient|resident)(?:'s)?\s+name\s+is|"
        r"(?:his|her)\s+name\s+is|name\s+is|"
        r"(?:applying|calling|intake)\s+for|"
        r"(?:verify|check|look\s*up)\s+(?:veteran\s+)?(?:status\s+for\s+)?|"
        r"i\s+am|this\s+is))\s+([A-Za-z][a-z]{1,20}\s+[A-Za-z][a-z]{1,20})\b"
    ),
    re.compile(r"^\s*([A-Z][a-z]{1,20}\s+[A-Z][a-z]{1,20})\s*$"),
)

_NON_NAME_STOPWORDS = {
    "illinois veterans",
    "united states",
    "skilled nursing",
    "memory care",
    "independent living",
    "quincy home",
    "manteno home",
    "chicago home",
    "lasalle home",
    "anna home",
    "medicare part",
    "power of",
    "living will",
}


def detect_veteran_name_in_text(text: str) -> str | None:
    """Detect a spoken/typed veteran name during Admissions & Intake conversation turns."""
    raw = " ".join(_VOICE_FILLER_RE.sub(" ", str(text or "")).split()).strip()
    if not raw:
        return None
    low = raw.lower()
    for key, canonical in _KNOWN_DEMO_PERSONAS.items():
        if key in low:
            return canonical

    for pat in _NAME_TRIGGER_PATTERNS:
        m = pat.search(raw)
        if m:
            candidate = " ".join(w.title() for w in m.group(1).split()).strip()
            if candidate.lower() not in _NON_NAME_STOPWORDS:
                return candidate
    return None


def _summarize_service_history(history_data: dict[str, Any] | None) -> dict[str, str]:
    episodes = (history_data or {}).get("data") or []
    if not isinstance(episodes, list) or not episodes:
        return {"branch": "", "discharge_status": "", "period": "", "summary": ""}
    first = episodes[0].get("attributes") or {}
    branch = str(first.get("branch_of_service") or "").strip()
    discharge = str(first.get("discharge_status") or "").strip()
    start_dt = str(first.get("start_date") or "").strip()
    end_dt = str(first.get("end_date") or "").strip()
    period = f"{start_dt[:4]}–{end_dt[:4]}" if start_dt and end_dt else (start_dt[:4] if start_dt else "")
    parts = [p for p in (branch, period, discharge.title() if discharge else "") if p]
    return {
        "branch": branch,
        "discharge_status": discharge,
        "period": period,
        "summary": " • ".join(parts),
    }


class VAIntakeEnrichmentOrchestrator:
    """Runs live parallel Federal VA API verification & FHIR clinical pre-population for Admissions."""

    def __init__(self, settings: Settings, client: VASandboxClient) -> None:
        self.settings = settings
        self.client = client

    async def enrich_intake_applicant(
        self,
        *,
        applicant_name: str,
        first_name: str | None = None,
        last_name: str | None = None,
        birth_date: str | None = None,
        street_address_line1: str | None = None,
        city: str | None = None,
        state: str | None = None,
        zipcode: str | None = None,
        fhir_icn: str | None = None,
    ) -> dict[str, Any]:
        """Call live VA Confirmation v1, Service History & Eligibility v2 (CCG), and Patient Health FHIR R4."""
        self.client.assert_live_mode()
        readiness = self.settings.va_credentials_readiness()

        # Use explicit demographics when supplied, else map transparently to VA's live synthetic sandbox profile
        has_explicit_demo = bool(first_name and last_name and birth_date and street_address_line1 and city and zipcode)
        if has_explicit_demo:
            demo = {
                "first_name": first_name,
                "last_name": last_name,
                "birth_date": birth_date,
                "street_address_line1": street_address_line1,
                "city": city,
                "state": (state or "TX")[:2].upper(),
                "zipcode": zipcode,
                "country": "USA",
                "fhir_icn": fhir_icn or _SANDBOX_SYNTHETIC_VA_USER["fhir_icn"],
            }
            sandbox_mapping_note = "Direct demographic query against Federal VA Lighthouse Sandbox"
        else:
            demo = dict(_SANDBOX_SYNTHETIC_VA_USER)
            if fhir_icn:
                demo["fhir_icn"] = fhir_icn
            sandbox_mapping_note = (
                f"Demo applicant '{applicant_name}' mapped to live VA Sandbox synthetic record "
                f"({demo['first_name']} {demo['last_name']} / FHIR ICN {demo['fhir_icn']}) — 100% real sandbox-api.va.gov calls"
            )

        async def _run_confirmation() -> dict[str, Any] | None:
            if not readiness["tier1_confirmation"]:
                return None
            svc = VeteranConfirmationService(self.settings, self.client)
            env = await svc.confirm_status(
                VeteranConfirmationRequest(
                    firstName=str(demo["first_name"]),
                    lastName=str(demo["last_name"]),
                    birthDate=str(demo["birth_date"]),
                    streetAddressLine1=str(demo["street_address_line1"]),
                    city=str(demo["city"]),
                    state=str(demo["state"]),
                    zipCode=str(demo["zipcode"]),
                    country=str(demo["country"]),
                )
            )
            return env.model_dump()

        async def _run_ccg_eligibility() -> dict[str, Any] | None:
            if not readiness["tier2_verification_ccg"]:
                return None
            token, token_tele = await fetch_ccg_access_token(self.settings, self.client)
            svc = ServiceHistoryEligibilityService(self.settings, self.client)
            profile = await svc.get_ccg_veteran_profile(
                DemographicMatchV2Request(
                    first_name=str(demo["first_name"]),
                    last_name=str(demo["last_name"]),
                    birth_date=str(demo["birth_date"]),
                    street_address_line1=str(demo["street_address_line1"]),
                    city=str(demo["city"]),
                    state=str(demo["state"]),
                    zipcode=str(demo["zipcode"]),
                    country=str(demo["country"]),
                ),
                token,
            )
            if token_tele is not None:
                profile["token_exchange_telemetry"] = token_tele
            return profile

        async def _run_fhir_health() -> dict[str, Any] | None:
            if not readiness["tier2_fhir_patient_health_ccg"]:
                return None
            svc = VAFhirHealthService(self.settings, self.client)
            return await svc.fetch_clinical_summary(str(demo["fhir_icn"]))

        conf_res, ccg_res, fhir_res = await asyncio.gather(
            _run_confirmation(),
            _run_ccg_eligibility(),
            _run_fhir_health(),
            return_exceptions=True,
        )

        # Normalize any individual upstream error cleanly without failing sibling VA calls
        def _safe_dict(val: Any) -> dict[str, Any] | None:
            if isinstance(val, Exception):
                return {"ok": False, "error": str(val)}
            return val if isinstance(val, dict) else None

        conf = _safe_dict(conf_res)
        ccg = _safe_dict(ccg_res)
        fhir = _safe_dict(fhir_res)

        confirmation_status = "UNAVAILABLE"
        if conf and conf.get("ok") and isinstance(conf.get("data"), dict):
            confirmation_status = str(conf["data"].get("veteran_status") or "unknown").upper()
        elif conf:
            confirmation_status = "ERROR"

        hist_summary = _summarize_service_history(
            (ccg.get("service_history") or {}).get("data") if ccg else None
        )
        fee_exemption = (ccg or {}).get("idva_fee_exemption") or {}
        rating_pct = fee_exemption.get("combined_disability_rating")

        conditions = (fhir or {}).get("active_conditions") or []
        medications = (fhir or {}).get("active_medications") or []
        allergies = (fhir or {}).get("allergies") or []
        immunizations = (fhir or {}).get("immunizations") or []

        badges: list[str] = []
        if confirmation_status == "CONFIRMED":
            badges.append("VA Title 38 Confirmed (Live)")
        elif confirmation_status != "UNAVAILABLE":
            badges.append(f"VA Status: {confirmation_status}")
        if hist_summary["branch"]:
            badges.append(f"VA Service: {hist_summary['branch']}")
        if rating_pct is not None:
            badges.append(f"VA Rating: {rating_pct}% (Live CCG)")
        if conditions:
            badges.append(f"VA FHIR: {len(conditions)} Active Conditions")
        if medications:
            badges.append(f"VA FHIR: {len(medications)} Active Meds")

        telemetry_summary: list[dict[str, Any]] = []
        if conf and isinstance(conf.get("telemetry"), dict):
            telemetry_summary.append({"api": "Veteran Confirmation v1", **conf["telemetry"]})
        if ccg:
            for label, key in (
                ("Verification v2 Status", "status"),
                ("Verification v2 Service History", "service_history"),
                ("Verification v2 Disability Rating", "disability_rating"),
                ("Verification v2 Enrolled Benefits", "enrolled_benefits"),
            ):
                node = ccg.get(key)
                if isinstance(node, dict) and isinstance(node.get("telemetry"), dict):
                    telemetry_summary.append({"api": label, **node["telemetry"]})
        if fhir and isinstance(fhir.get("telemetry"), dict):
            for label, key in (
                ("FHIR R4 Patient", "patient"),
                ("FHIR R4 Conditions", "conditions"),
                ("FHIR R4 Allergies", "allergies"),
                ("FHIR R4 Medications", "medications"),
                ("FHIR R4 Immunizations", "immunizations"),
            ):
                t = fhir["telemetry"].get(key)
                if isinstance(t, dict):
                    telemetry_summary.append({"api": label, **t})

        return {
            "ok": any(
                isinstance(x, dict) and x.get("ok")
                for x in (conf, ccg, fhir)
            ),
            "applicant_name": applicant_name,
            "sandbox_mapping_note": sandbox_mapping_note,
            "confirmation_status": confirmation_status,
            "service_history": hist_summary,
            "combined_disability_rating": rating_pct,
            "idva_fee_exemption": fee_exemption,
            "clinical_fhir": {
                "patient_icn": demo["fhir_icn"],
                "fhir_patient_name": (fhir or {}).get("fhir_patient_name") or "",
                "active_conditions": conditions,
                "active_medications": medications,
                "allergies": allergies,
                "immunizations": immunizations,
                "counts": (fhir or {}).get("counts") or {},
            },
            "badges": badges,
            "telemetry_summary": telemetry_summary,
        }
