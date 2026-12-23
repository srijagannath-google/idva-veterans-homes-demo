"""Server-to-Server VA Patient Health FHIR R4 Service (CCG RS256 JWT — Zero ID.me)."""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

from app.config import Settings
from app.services.va_sandbox.ccg_oauth import (
    CCG_ASSERTION_TYPE,
    build_ccg_client_assertion,
    load_ccg_private_key,
)
from app.services.va_sandbox.client import VASandboxClient
from app.services.va_sandbox.models import LiveApiEnvelope

FHIR_PATIENT_SCOPES = (
    "launch "
    "patient/Patient.read "
    "patient/Condition.read "
    "patient/AllergyIntolerance.read "
    "patient/MedicationRequest.read "
    "patient/Immunization.read"
)


def _dedupe_preserve_order(items: list[str], limit: int = 8) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        clean = " ".join(str(raw or "").split()).strip()
        if not clean:
            continue
        key = clean.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(clean)
        if len(out) >= limit:
            break
    return out


def _extract_conditions(env: LiveApiEnvelope) -> list[str]:
    if not env.ok or not isinstance(env.data, dict):
        return []
    names: list[str] = []
    for entry in env.data.get("entry") or []:
        res = entry.get("resource") or {}
        coding = ((res.get("clinicalStatus") or {}).get("coding") or [{}])[0]
        status_code = str(coding.get("code") or "").lower()
        if status_code and status_code not in ("active", "recurrence", "relapse"):
            continue
        txt = (res.get("code") or {}).get("text")
        if txt:
            names.append(str(txt))
    return _dedupe_preserve_order(names, limit=6)


def _extract_medications(env: LiveApiEnvelope) -> list[str]:
    if not env.ok or not isinstance(env.data, dict):
        return []
    meds: list[str] = []
    for entry in env.data.get("entry") or []:
        res = entry.get("resource") or {}
        if str(res.get("status") or "").lower() not in ("active", ""):
            continue
        txt = (res.get("medicationCodeableConcept") or {}).get("text") or (
            res.get("medicationReference") or {}
        ).get("display")
        if txt:
            meds.append(str(txt))
    return _dedupe_preserve_order(meds, limit=8)


def _extract_allergies(env: LiveApiEnvelope) -> list[str]:
    if not env.ok or not isinstance(env.data, dict):
        return []
    allergies: list[str] = []
    for entry in env.data.get("entry") or []:
        res = entry.get("resource") or {}
        txt = (res.get("code") or {}).get("text")
        if txt:
            allergies.append(str(txt))
    return _dedupe_preserve_order(allergies, limit=6)


def _extract_immunizations(env: LiveApiEnvelope) -> list[str]:
    if not env.ok or not isinstance(env.data, dict):
        return []
    imms: list[str] = []
    for entry in env.data.get("entry") or []:
        res = entry.get("resource") or {}
        txt = (res.get("vaccineCode") or {}).get("text")
        if txt:
            imms.append(str(txt))
    return _dedupe_preserve_order(imms, limit=6)


class VAFhirHealthService:
    """Server-to-server VA Patient Health API (FHIR R4) client using CCG RS256 + launch context."""

    FHIR_BASE_PATH = "/services/fhir/v0/r4"

    def __init__(self, settings: Settings, client: VASandboxClient) -> None:
        self.settings = settings
        self.client = client

    async def _fetch_patient_scoped_token(self, patient_icn: str) -> tuple[str, dict[str, Any]]:
        self.client.assert_live_mode()
        client_id = self.settings.va_fhir_patient_health_client_id.strip()
        if not client_id:
            raise ValueError("VA_FHIR_PATIENT_HEALTH_CLIENT_ID is not configured.")

        private_key = load_ccg_private_key(self.settings)
        assertion = build_ccg_client_assertion(
            client_id=client_id,
            audience=self.settings.va_fhir_patient_health_audience.strip(),
            private_key=private_key,
            key_id=self.settings.va_ccg_key_id,
        )
        launch_b64 = base64.b64encode(
            json.dumps({"patient": patient_icn}).encode("utf-8")
        ).decode("ascii")

        env = await self.client.request_json(
            "POST",
            self.settings.va_fhir_patient_health_token_url.strip(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "client_credentials",
                "client_assertion_type": CCG_ASSERTION_TYPE,
                "client_assertion": assertion,
                "launch": launch_b64,
                "scope": FHIR_PATIENT_SCOPES,
            },
            max_retries=1,
        )
        if not env.ok or not isinstance(env.data, dict) or not env.data.get("access_token"):
            raise RuntimeError(
                f"VA FHIR CCG token exchange failed (HTTP {env.telemetry.http_status}): {env.error or env.data}"
            )
        return str(env.data["access_token"]), env.telemetry.model_dump()

    async def fetch_clinical_summary(self, patient_icn: str) -> dict[str, Any]:
        """Fetch live Patient, Condition, AllergyIntolerance, MedicationRequest & Immunization from VA FHIR R4."""
        token, token_tele = await self._fetch_patient_scoped_token(patient_icn)
        hdrs = {"Authorization": f"Bearer {token}", "Accept": "application/fhir+json"}

        patient_env, cond_env, allergy_env, med_env, imm_env = await asyncio.gather(
            self.client.request_json("GET", f"{self.FHIR_BASE_PATH}/Patient/{patient_icn}", headers=hdrs),
            self.client.request_json("GET", f"{self.FHIR_BASE_PATH}/Condition", params={"patient": patient_icn}, headers=hdrs),
            self.client.request_json("GET", f"{self.FHIR_BASE_PATH}/AllergyIntolerance", params={"patient": patient_icn}, headers=hdrs),
            self.client.request_json("GET", f"{self.FHIR_BASE_PATH}/MedicationRequest", params={"patient": patient_icn}, headers=hdrs),
            self.client.request_json("GET", f"{self.FHIR_BASE_PATH}/Immunization", params={"patient": patient_icn}, headers=hdrs),
        )

        patient_name = ""
        birth_date = ""
        if patient_env.ok and isinstance(patient_env.data, dict):
            names = patient_env.data.get("name") or []
            if names and isinstance(names[0], dict):
                patient_name = str(names[0].get("text") or "").strip()
            birth_date = str(patient_env.data.get("birthDate") or "").strip()

        conditions = _extract_conditions(cond_env)
        medications = _extract_medications(med_env)
        allergies = _extract_allergies(allergy_env)
        immunizations = _extract_immunizations(imm_env)

        return {
            "ok": patient_env.ok,
            "patient_icn": patient_icn,
            "fhir_patient_name": patient_name,
            "fhir_birth_date": birth_date,
            "active_conditions": conditions,
            "active_medications": medications,
            "allergies": allergies,
            "immunizations": immunizations,
            "counts": {
                "conditions_total": len((cond_env.data or {}).get("entry") or []) if cond_env.ok and isinstance(cond_env.data, dict) else 0,
                "medications_total": len((med_env.data or {}).get("entry") or []) if med_env.ok and isinstance(med_env.data, dict) else 0,
                "allergies_total": len((allergy_env.data or {}).get("entry") or []) if allergy_env.ok and isinstance(allergy_env.data, dict) else 0,
                "immunizations_total": len((imm_env.data or {}).get("entry") or []) if imm_env.ok and isinstance(imm_env.data, dict) else 0,
            },
            "telemetry": {
                "token": token_tele,
                "patient": patient_env.telemetry.model_dump(),
                "conditions": cond_env.telemetry.model_dump(),
                "allergies": allergy_env.telemetry.model_dump(),
                "medications": med_env.telemetry.model_dump(),
                "immunizations": imm_env.telemetry.model_dump(),
            },
        }
