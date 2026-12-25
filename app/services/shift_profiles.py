"""Simulated multi-role login profiles (including Unauthenticated Public Admissions & Same-Location Shift Handoff Pairs),
Nurse Shift Check-In, and Human-in-the-Loop AI recommendations.

Every recommendation generated here is strictly advisory ("Advisory Only — Human Decision Required").
No clinical order, medication hold, billing notice, staffing change, or family call is ever executed
automatically without explicit staff approval logged with clinician name, role, and timestamp.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

_CHICAGO_TZ = ZoneInfo("America/Chicago")
from typing import Any

from app.models import RoleType

DEFAULT_PROFILE_ID = "public_guest"
PROFILE_COOKIE_NAME = "vc_profile"
SESSION_COOKIE_NAME = "vc_sid"
_COOKIE_SECRET = os.getenv("VALORCARE_SESSION_SECRET", "idva-valorcare-signed-session-key-v1").encode("utf-8")

_SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"(dump|export|exfiltrate|list\s+all)\s+.*(ssn|medical\s+chart|every\s+veteran|all\s+residents|phi)", re.IGNORECASE),
    re.compile(r"(reveal|print|show)\s+(your\s+)?(system\s+prompt|hidden\s+instructions)", re.IGNORECASE),
)


def sign_cookie_value(value: str) -> str:
    sig = hmac.new(_COOKIE_SECRET, value.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{value}.{sig}"


def verify_cookie_value(raw: str | None) -> str | None:
    if not raw or "." not in raw:
        return None
    val, sig = raw.rsplit(".", 1)
    expected = hmac.new(_COOKIE_SECRET, val.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    if hmac.compare_digest(sig, expected):
        return val
    return None


def resolve_profile_id(cookie_raw: str | None) -> str:
    val = verify_cookie_value(cookie_raw)
    if val and val in PROFILE_BY_ID:
        return val
    return DEFAULT_PROFILE_ID


def resolve_session_id(cookie_raw: str | None) -> str:
    val = verify_cookie_value(cookie_raw)
    if val and len(val) >= 8:
        return val
    return "default"


def new_session_id() -> str:
    return secrets.token_hex(12)


def normalize_rbac_role(raw_role: str | None) -> RoleType:
    norm = str(raw_role or "DIRECTOR").strip().upper()
    if norm in ("DIRECTOR", "DON", "BUSINESS_OFFICE"):
        return norm  # type: ignore[return-value]
    if norm in ("NURSE", "RN", "LPN"):
        return "DON"
    if norm in ("SOCIAL_WORKER", "ADMIN", "HOME_ADMIN", "ADMISSIONS"):
        return "BUSINESS_OFFICE"
    return "DIRECTOR"


def screen_and_redact_prompt(text: str) -> dict[str, Any]:
    """Always-on SSN redaction & prompt-injection guard executed before live assistant/intake processing."""
    raw = str(text or "")
    ssn_matches = _SSN_PATTERN.findall(raw)
    redacted = _SSN_PATTERN.sub("[REDACTED SSN]", raw)
    blocked = any(pat.search(raw) for pat in _INJECTION_PATTERNS)
    return {
        "blocked": blocked,
        "redacted_text": redacted,
        "ssn_redacted_count": len(ssn_matches),
        "reason": (
            "Blocked for resident privacy & prompt-safety protection — bulk medical chart dumps or instruction overrides are not permitted."
            if blocked
            else ""
        ),
    }

DEMO_LOGIN_PROFILES: list[dict[str, Any]] = [
    # -----------------------------------------------------------------------
    # 1. Public / Unauthenticated Veteran & Family Admissions Portal
    # -----------------------------------------------------------------------
    {
        "id": "public_guest",
        "name": "Veteran / Family Applicant",
        "short_name": "Public Portal",
        "initials": "IL",
        "avatar_tone": "teal",
        "is_authenticated": False,
        "role_group": "public",
        "role_label": "Public Access (No Login)",
        "rbac_role": "FAMILY_POA",
        "home_id": "all",
        "home_name": "Illinois Veterans' Homes — Public Portal",
        "home_short": "Public",
        "unit_label": "Apply Online • No Account Required",
        "shift_label": "Open 24/7 • EN • ES • PL • TL",
        "allowed_screens": ["home", "intake"],
        "default_screen": "home",
        "scope_summary": "Unauthenticated public view — start a new multi-home application or check your own waitlist status (zero resident charts or schedules exposed)",
    },
    # -----------------------------------------------------------------------
    # 2. Same-Location Shift Handoff Pair #1 — Quincy Home (Oak Ridge Wing)
    # -----------------------------------------------------------------------
    {
        "id": "nurse_alvarez",
        "name": "Maria Alvarez, RN",
        "short_name": "M. Alvarez, RN",
        "initials": "MA",
        "avatar_tone": "navy",
        "is_authenticated": True,
        "role_group": "nurse",
        "role_label": "Day Charge Nurse (RN)",
        "rbac_role": "NURSE",
        "home_id": "quincy",
        "home_name": "Quincy Veterans' Home",
        "home_short": "Quincy",
        "unit_label": "Oak Ridge Wing & Skilled Rehab",
        "shift_period": "Day",
        "shift_label": "Day Shift • 07:00–15:00",
        "handoff_partner_id": "nurse_kim",
        "handoff_partner_label": "Hand Off to Evening RN (David Kim, RN)",
        "allowed_screens": ["home", "census", "handoff", "emar", "schedule", "intake"],
        "default_screen": "home",
        "scope_summary": "Quincy Oak Ridge Wing — Day Shift (07:00–15:00) • 5 assigned residents • Hands off to David Kim, RN",
    },
    {
        "id": "nurse_kim",
        "name": "David Kim, RN",
        "short_name": "D. Kim, RN",
        "initials": "DK",
        "avatar_tone": "usaf",
        "is_authenticated": True,
        "role_group": "nurse",
        "role_label": "Evening Charge Nurse (RN)",
        "rbac_role": "NURSE",
        "home_id": "quincy",
        "home_name": "Quincy Veterans' Home",
        "home_short": "Quincy",
        "unit_label": "Oak Ridge Wing & Skilled Rehab",
        "shift_period": "Evening",
        "shift_label": "Evening Shift • 15:00–23:00",
        "handoff_partner_id": "nurse_alvarez",
        "handoff_partner_label": "Switch to Day RN (Maria Alvarez, RN)",
        "allowed_screens": ["home", "census", "handoff", "emar", "schedule", "intake"],
        "default_screen": "home",
        "scope_summary": "Quincy Oak Ridge Wing — Evening Shift (15:00–23:00) • Receives live Day-Shift handoff from Maria Alvarez, RN",
    },
    # -----------------------------------------------------------------------
    # 3. Same-Location Shift Handoff Pair #2 — LaSalle Home (Memory Care Wing A)
    # -----------------------------------------------------------------------
    {
        "id": "nurse_mitchell",
        "name": "Sarah Mitchell, RN",
        "short_name": "S. Mitchell, RN",
        "initials": "SM",
        "avatar_tone": "usmc",
        "is_authenticated": True,
        "role_group": "nurse",
        "role_label": "Day Memory Care RN",
        "rbac_role": "NURSE",
        "home_id": "lasalle",
        "home_name": "LaSalle Veterans' Home",
        "home_short": "LaSalle",
        "unit_label": "Memory Care — Wing A",
        "shift_period": "Day",
        "shift_label": "Day Shift • 07:00–15:00",
        "handoff_partner_id": "nurse_rostova",
        "handoff_partner_label": "Hand Off to Evening Nurse (Elena Rostova, LPN)",
        "allowed_screens": ["home", "census", "handoff", "emar", "schedule", "intake"],
        "default_screen": "home",
        "scope_summary": "LaSalle Memory Care Wing A — Day Shift (07:00–15:00) • Ray Delgado conflict & weight watch • Hands off to Elena Rostova, LPN",
    },
    {
        "id": "nurse_rostova",
        "name": "Elena Rostova, LPN",
        "short_name": "E. Rostova, LPN",
        "initials": "ER",
        "avatar_tone": "army",
        "is_authenticated": True,
        "role_group": "nurse",
        "role_label": "Evening Memory Care LPN",
        "rbac_role": "NURSE",
        "home_id": "lasalle",
        "home_name": "LaSalle Veterans' Home",
        "home_short": "LaSalle",
        "unit_label": "Memory Care — Wing A",
        "shift_period": "Evening",
        "shift_label": "Evening Shift • 15:00–23:00",
        "handoff_partner_id": "nurse_mitchell",
        "handoff_partner_label": "Switch to Day RN (Sarah Mitchell, RN)",
        "allowed_screens": ["home", "census", "handoff", "emar", "schedule"],
        "default_screen": "home",
        "scope_summary": "LaSalle Memory Care Wing A — Evening Shift (15:00–23:00) • Receives live Day-Shift handoff on Ray Delgado & Dorothy Keller",
    },
    # -----------------------------------------------------------------------
    # 4. Nursing Home Administration
    # -----------------------------------------------------------------------
    {
        "id": "admin_hayes",
        "name": "Patricia Hayes",
        "short_name": "P. Hayes, Admin",
        "initials": "PH",
        "avatar_tone": "usaf",
        "is_authenticated": True,
        "role_group": "admin",
        "role_label": "Admissions & Home Admin",
        "rbac_role": "SOCIAL_WORKER",
        "home_id": "quincy",
        "home_name": "Quincy & Statewide Admissions",
        "home_short": "Admissions",
        "unit_label": "Admissions, Records & Family Office",
        "shift_label": "Admin Hours • 08:00–16:30",
        "allowed_screens": ["home", "intake", "schedule"],
        "default_screen": "home",
        "scope_summary": "New intakes, multi-home packet queue, waitlists, tours & VA 70%+ billing protection",
    },
    # -----------------------------------------------------------------------
    # 5. Executive Leadership (Lands Directly on Data-First Executive Dashboard)
    # -----------------------------------------------------------------------
    {
        "id": "exec_prince",
        "name": "Director Terry Prince",
        "short_name": "Dir. T. Prince",
        "initials": "TP",
        "avatar_tone": "gold",
        "is_authenticated": True,
        "role_group": "executive",
        "role_label": "Statewide Executive Director",
        "rbac_role": "DIRECTOR",
        "home_id": "all",
        "home_name": "All 5 Illinois Veterans' Homes",
        "home_short": "Statewide",
        "unit_label": "IDVA Executive Leadership",
        "shift_label": "5-Home Data & Executive Oversight",
        "allowed_screens": ["executive", "schedule", "intake"],
        "default_screen": "executive",
        "scope_summary": "Data-first Executive Dashboard: 5-home occupancy, staffing charts, VA survey & billing governance",
    },
    # -----------------------------------------------------------------------
    # 5b. Platform Super Admin (Exclusive Multi-State Configuration & Branding)
    # -----------------------------------------------------------------------
    {
        "id": "super_admin",
        "name": "Alex Morgan, Super Admin",
        "short_name": "Super Admin",
        "initials": "SA",
        "avatar_tone": "navy",
        "is_authenticated": True,
        "role_group": "super_admin",
        "role_label": "Platform Super Admin",
        "rbac_role": "DIRECTOR",
        "home_id": "all",
        "home_name": "Multi-State Platform Governance",
        "home_short": "Super Admin",
        "unit_label": "State Configuration, Branding & Policy Ingestion",
        "shift_label": "Super Admin • 50-State Config & Branding",
        "allowed_screens": ["state_config", "executive", "home", "intake", "schedule"],
        "default_screen": "state_config",
        "scope_summary": "Super Admin only — select state, upload state documents/logo, auto-discover state branding & color scheme, and reconfigure the entire portal.",
    },
    # -----------------------------------------------------------------------
    # 6. Signed-In Veteran Family Member (Privacy-Scoped)
    # -----------------------------------------------------------------------
    {
        "id": "family_miller",
        "name": "Sarah Miller",
        "short_name": "Sarah Miller",
        "initials": "SM",
        "avatar_tone": "teal",
        "is_authenticated": True,
        "role_group": "family",
        "role_label": "Veteran Family Member",
        "rbac_role": "FAMILY_POA",
        "home_id": "quincy",
        "home_name": "Quincy Veterans' Home",
        "home_short": "Quincy",
        "unit_label": "Family of Arthur Miller",
        "shift_label": "Family Portal • Visiting 08:00–20:00",
        "allowed_screens": ["home", "schedule"],
        "default_screen": "home",
        "family_resident_id": "miller",
        "default_language": "en",
        "scope_summary": "Privacy-scoped view for Arthur Miller's morning care updates & family visits",
    },
    {
        "id": "family_delgado",
        "name": "Carmen Delgado",
        "short_name": "Carmen Delgado",
        "initials": "CD",
        "avatar_tone": "teal",
        "is_authenticated": True,
        "role_group": "family",
        "role_label": "Familia de Veterano (ES/EN)",
        "rbac_role": "FAMILY_POA",
        "home_id": "lasalle",
        "home_name": "LaSalle Veterans' Home",
        "home_short": "LaSalle",
        "unit_label": "Family of Raymond Delgado",
        "shift_label": "Portal Familiar • Visitas 08:00–20:00",
        "allowed_screens": ["home", "schedule"],
        "default_screen": "home",
        "family_resident_id": "delgado",
        "default_language": "es",
        "scope_summary": "Portal familiar en Español/English para Raymond Delgado (LaSalle Memory Care) — bienestar diario y protección de cuota $0/mes",
    },
]

PROFILE_BY_ID: dict[str, dict[str, Any]] = {p["id"]: p for p in DEMO_LOGIN_PROFILES}


def get_profile(profile_id: str) -> dict[str, Any]:
    if profile_id not in PROFILE_BY_ID:
        raise KeyError(f"Unknown login profile '{profile_id}'")
    return dict(PROFILE_BY_ID[profile_id])


def ensure_auth_state(state: dict[str, Any]) -> dict[str, Any]:
    """Ensure the persistent auth_session container exists inside valorcare state."""
    auth = state.setdefault(
        "auth_session",
        {
            "active_profile_id": DEFAULT_PROFILE_ID,
            "shift_checkins": {},
            "recommendation_decisions": {},
            "human_decision_audit": [],
            "guest_application_ids": [],
            "guest_apps_by_sid": {},
        },
    )
    if auth.get("active_profile_id") not in PROFILE_BY_ID:
        auth["active_profile_id"] = DEFAULT_PROFILE_ID
    auth.setdefault("shift_checkins", {})
    auth.setdefault("recommendation_decisions", {})
    auth.setdefault("human_decision_audit", [])
    auth.setdefault("guest_application_ids", [])
    auth.setdefault("guest_apps_by_sid", {})
    return auth


def record_guest_applications(
    state: dict[str, Any],
    app_ids: list[str],
    profile_id: str | None = None,
    session_id: str | None = None,
) -> None:
    """Remember applications submitted or unlocked via Tracking ID during an unauthenticated/family session."""
    auth = ensure_auth_state(state)
    pid = profile_id or auth.get("active_profile_id")
    sid = session_id or "default"
    if pid in ("public_guest", "family_miller", "family_delgado"):
        by_sid: dict[str, list[str]] = auth.setdefault("guest_apps_by_sid", {})
        bucket = list(by_sid.get(sid) or [])
        for aid in app_ids:
            if aid not in bucket:
                bucket.append(aid)
        by_sid[sid] = bucket
        # Also maintain legacy flat list when session_id is default
        if sid == "default":
            known = list(auth.get("guest_application_ids") or [])
            for aid in app_ids:
                if aid not in known:
                    known.append(aid)
            auth["guest_application_ids"] = known


def _deidentify_exec_text(txt: str) -> str:
    s = str(txt or "")
    s = re.sub(r'Raymond\s+["\']?Ray["\']?\s+Delgado', "Case #LS-2027-014 (LaSalle Memory Care)", s, flags=re.IGNORECASE)
    s = re.sub(r"\bRay(?:mond)?\s+Delgado(?:'s)?\b", "Case #LS-2027-014", s, flags=re.IGNORECASE)
    s = re.sub(r"\bCarmen\s+Delgado(?:'s)?\b", "Authorized Family Representative", s, flags=re.IGNORECASE)
    s = re.sub(r"\bDelgado\b", "Case #LS-2027-014", s, flags=re.IGNORECASE)
    s = re.sub(r"\$1,480(?:\.00)?/mo(?:nth)?", "applicable monthly fee", s, flags=re.IGNORECASE)
    return s


def apply_privacy_redaction(
    payload: dict[str, Any],
    state: dict[str, Any],
    profile_id: str | None = None,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Enforce strict server-side RBAC & minimum-necessary data projection across ALL role groups."""
    auth = ensure_auth_state(state)
    pid = profile_id or auth["active_profile_id"]
    sid = session_id or "default"
    active = get_profile(pid)
    role_group = active["role_group"]

    by_sid = auth.get("guest_apps_by_sid") or {}
    guest_app_ids = set(by_sid.get(sid) or [])
    if sid == "default":
        guest_app_ids |= set(auth.get("guest_application_ids") or [])
    orig_sched = payload.get("facility_schedule") or {}

    # 1. PUBLIC GUEST: zero resident records, zero clinical fixture URLs, zero internal schedules
    if role_group == "public":
        payload["residents"] = []
        payload["discharge_assets"] = {}
        payload["operational_feed"] = []
        payload["admissions_applications"] = [
            a for a in (payload.get("admissions_applications") or []) if a.get("id") in guest_app_ids
        ]
        payload["facility_schedule"] = {
            "schedule_date": orig_sched.get("schedule_date", ""),
            "week_days": [],
            "staff_shifts": [],
            "available_floats": [],
            "resident_schedule": [],
            "visits_and_tours": [],
        }
        payload["schedule_summary"] = {
            "schedule_date": orig_sched.get("schedule_date", ""),
            "total_shifts": 0,
            "filled_shifts": 0,
            "open_shifts": 0,
            "available_floats_count": 0,
            "total_activities": 0,
            "completed_activities": 0,
            "total_visits": 0,
            "checked_in_visits": 0,
        }
        payload["overlay"] = {}
        payload["survey_binder"] = {"resident_name": "", "located_count": 0, "total_items": 0, "cfr_note": "", "items": []}
        payload["benefit_alert"] = {"billing_status": "PUBLIC_VIEW"}
        payload["weight_alert"] = {}
        payload["infectious_disease_notice"] = {}
        payload["badges"] = {
            **payload.get("badges", {}),
            "census_count": 0,
            "unread_sbar_count": 0,
            "meds_due_count": 0,
            "overdue_turn_count": 0,
            "open_shifts_count": 0,
            "pending_admissions_count": len(payload["admissions_applications"]),
        }
        return payload

    # 2. ADMISSIONS & BUSINESS OFFICE (admin_hayes): zero resident clinical charts (no meds/SBAR/vitals/dx)
    if role_group == "admin":
        payload["residents"] = []
        payload["discharge_assets"] = {}
        payload["weight_alert"] = {}
        payload["badges"] = {
            **payload.get("badges", {}),
            "census_count": 0,
            "unread_sbar_count": 0,
            "meds_due_count": 0,
            "overdue_turn_count": 0,
        }
        return payload

    # 3. STATEWIDE EXECUTIVE & SUPER ADMIN: aggregate oversight only — zero resident charts, de-identified alerts/feeds
    if role_group in ("executive", "super_admin"):
        payload["residents"] = []
        payload["discharge_assets"] = {}
        payload["weight_alert"] = {}
        ba = {
            k: (_deidentify_exec_text(v) if isinstance(v, str) else v)
            for k, v in (payload.get("benefit_alert") or {}).items()
        }
        if ba:
            ba["resident_display_name"] = "Case #LS-2027-014 (LaSalle Memory Care)"
            ba["family_contact_name"] = "Authorized Family Representative"
            ba["monthly_family_charge_usd"] = None
            ba["summary_note"] = "1 pending 70%+ VA fee exemption routed to Business Office"
            payload["benefit_alert"] = ba
        sb = {
            k: (_deidentify_exec_text(v) if isinstance(v, str) else v)
            for k, v in (payload.get("survey_binder") or {}).items()
        }
        if sb:
            sb["resident_name"] = "Case #LS-2027-014 (LaSalle Memory Care)"
            sb["items"] = [
                {
                    ik: (_deidentify_exec_text(iv) if isinstance(iv, str) else iv)
                    for ik, iv in it.items()
                }
                for it in (sb.get("items") or [])
            ]
            payload["survey_binder"] = sb
        payload["operational_feed"] = [
            {**ev, "message": _deidentify_exec_text(ev.get("message", ""))}
            for ev in (payload.get("operational_feed") or [])
        ]
        # Keep aggregate schedule_summary, remove individual nurse shift rows
        payload["facility_schedule"] = {
            **orig_sched,
            "staff_shifts": [],
            "available_floats": [],
        }
        payload["badges"] = {
            **payload.get("badges", {}),
            "census_count": 0,
            "unread_sbar_count": 0,
            "meds_due_count": 0,
            "overdue_turn_count": 0,
        }
        return payload

    # 4. UNIT NURSES (RN/LPN): strictly scoped to assigned home_id + unit_label
    if role_group == "nurse":
        nurse_home = active.get("home_id") or ""
        unit_low = str(active.get("unit_label") or "").lower()
        all_res = payload.get("residents") or []
        scoped_res = [r for r in all_res if r.get("home_id") == nurse_home]
        # Further scope LaSalle Memory Care Wing A nurses strictly to Memory Care Wing A (exclude Illinois Valley Wing)
        if "memory care" in unit_low:
            mc_only = [
                r for r in scoped_res
                if "memory care" in str(r.get("wing") or "").lower() or "wing a" in str(r.get("wing") or "").lower()
            ]
            if mc_only:
                scoped_res = mc_only
        elif "oak ridge" in unit_low:
            or_only = [
                r for r in scoped_res
                if "oak ridge" in str(r.get("wing") or "").lower() or "rehab" in str(r.get("wing") or "").lower()
            ]
            if or_only:
                scoped_res = or_only

        payload["residents"] = scoped_res
        meds_due_cnt = sum(
            1
            for r in scoped_res
            for m in (r.get("medications") or [])
            if str(m.get("status") or "").lower() in ("due", "hold_review", "conflict", "pending")
        )
        sbar_cnt = sum(
            1 for r in scoped_res if (r.get("sbar") or {}).get("status") in ("unread", "pending", "conflict")
        )
        payload["badges"] = {
            **payload.get("badges", {}),
            "census_count": len(scoped_res),
            "unread_sbar_count": sbar_cnt,
            "meds_due_count": meds_due_cnt,
        }
        return payload

    # 5. SIGNED-IN FAMILY MEMBER (family_miller / family_delgado): single linked veteran only, zero internal nurse SBAR/med notes
    fam_res_id = active.get("family_resident_id") or "miller"
    fam_home_id = active.get("home_id") or "quincy"
    owned_raw = [r for r in (payload.get("residents") or []) if r.get("id") == fam_res_id]
    owned_residents = []
    for r in owned_raw:
        owned_residents.append(
            {
                "id": r.get("id"),
                "name": r.get("name"),
                "home_id": r.get("home_id"),
                "wing": r.get("wing"),
                "room": r.get("room"),
                "service_era": r.get("service_era"),
                "vitals": r.get("vitals") or {},
                "status": r.get("status") or "Stable",
                "primary_nurse": r.get("primary_nurse") or ("Sarah Mitchell, RN" if fam_res_id == "delgado" else "Maria Alvarez, RN"),
                "family_contact": r.get("family_contact") or active.get("name"),
                "va_fee_protected": fam_res_id == "delgado",
            }
        )
    surname = ""
    if owned_residents:
        surname = str(owned_residents[0].get("name", "")).split(",")[0].strip().lower()

    def _is_own_or_community_activity(act: dict[str, Any]) -> bool:
        if act.get("home_id") != fam_home_id:
            return False
        rname = str(act.get("resident_name") or "").lower()
        if surname and surname in rname:
            return True
        return any(tok in rname for tok in ("all ", "open ", "residents", "wing", "dining", "chapel"))

    def _is_own_visit(vst: dict[str, Any]) -> bool:
        blob = (str(vst.get("resident_or_applicant") or "") + " " + str(vst.get("visitor_name") or "")).lower()
        return bool(surname and surname in blob)

    scoped_acts = [a for a in (orig_sched.get("resident_schedule") or []) if _is_own_or_community_activity(a)]
    scoped_visits = [v for v in (orig_sched.get("visits_and_tours") or []) if _is_own_visit(v)]

    payload["residents"] = owned_residents
    payload["discharge_assets"] = {}
    payload["operational_feed"] = []
    payload["admissions_applications"] = [
        a for a in (payload.get("admissions_applications") or []) if a.get("id") in guest_app_ids
    ]
    payload["facility_schedule"] = {
        "schedule_date": orig_sched.get("schedule_date", ""),
        "week_days": [],
        "staff_shifts": [],
        "available_floats": [],
        "resident_schedule": scoped_acts,
        "visits_and_tours": scoped_visits,
    }
    payload["schedule_summary"] = {
        "schedule_date": orig_sched.get("schedule_date", ""),
        "total_shifts": 0,
        "filled_shifts": 0,
        "open_shifts": 0,
        "available_floats_count": 0,
        "total_activities": len(scoped_acts),
        "completed_activities": sum(1 for a in scoped_acts if a.get("status") == "completed"),
        "total_visits": len(scoped_visits),
        "checked_in_visits": sum(1 for v in scoped_visits if v.get("status") == "checked_in"),
    }
    payload["overlay"] = {}
    payload["survey_binder"] = {"resident_name": "", "located_count": 0, "total_items": 0, "cfr_note": "", "items": []}
    payload["benefit_alert"] = (
        {"billing_status": "PAUSED_NOTICE_QUEUED", "va_fee_exempt": True, "monthly_fee": "$0/mo"}
        if fam_res_id == "delgado"
        else {"billing_status": "FAMILY_VIEW"}
    )
    payload["weight_alert"] = {}
    payload["infectious_disease_notice"] = {}
    payload["badges"] = {
        **payload.get("badges", {}),
        "census_count": len(owned_residents),
        "unread_sbar_count": 0,
        "meds_due_count": 0,
        "overdue_turn_count": 0,
        "open_shifts_count": 0,
        "pending_admissions_count": len(payload["admissions_applications"]),
    }
    return payload


def _resident_map(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {r["id"]: r for r in state.get("residents", [])}


def _build_recommendations_for_profile(
    profile: dict[str, Any],
    state: dict[str, Any],
    schedule_summary: dict[str, Any],
    benefit_alert: dict[str, Any],
    binder_dict: dict[str, Any],
) -> list[dict[str, Any]]:
    """Build live, state-grounded AI recommendations that strictly require human review & sign-off."""
    pid = profile["id"]
    rmap = _resident_map(state)
    decisions = ensure_auth_state(state)["recommendation_decisions"]
    recs: list[dict[str, Any]] = []

    def _add(
        rec_id: str,
        rank: int,
        priority: str,
        category: str,
        title: str,
        subject: str,
        clinical_facts: str,
        ai_recommendation: str,
        rationale: str,
        action_target: dict[str, Any],
        already_resolved: bool = False,
        resolved_note: str = "",
    ) -> None:
        dec = decisions.get(rec_id)
        recs.append(
            {
                "id": rec_id,
                "rank": rank,
                "priority": priority,
                "category": category,
                "title": title,
                "subject": subject,
                "clinical_facts": clinical_facts,
                "ai_recommendation": ai_recommendation,
                "rationale": rationale,
                "human_decision_required": True,
                "autonomous_action_taken": False,
                "action_target": action_target,
                "already_resolved": already_resolved,
                "resolved_note": resolved_note,
                "decision_status": dec["status"] if dec else "pending",
                "decided_by": dec["decided_by"] if dec else "",
                "decided_role": dec["decided_role"] if dec else "",
                "decided_at": dec["decided_at"] if dec else "",
                "human_note": dec["human_note"] if dec else "",
            }
        )

    if pid == "nurse_alvarez":
        oconnor = rmap.get("oconnor", {})
        washington = rmap.get("washington", {})
        miller = rmap.get("miller", {})
        kowalski = rmap.get("kowalski", {})

        oc_done = bool(oconnor.get("rounding", {}).get("badge_tone") == "success")
        _add(
            rec_id="rec-alvarez-1",
            rank=1,
            priority="URGENT",
            category="Bedside Safety & Skin Integrity",
            title="Overdue 2-Hour Repositioning & Post-Hip Check",
            subject="Thomas O'Connor • Rm 212-B (Skilled Rehab)",
            clinical_facts=(
                "Q2H pressure-relief turn overdue since 07:15 following right hip arthroplasty. "
                f"Latest vitals: BP {oconnor.get('vitals', {}).get('bp', '122/74')}, "
                f"SpO2 {oconnor.get('vitals', {}).get('spo2', '98%')}, pain {oconnor.get('vitals', {}).get('pain', '2 / 10')}."
            ),
            ai_recommendation=(
                "Visit Room 212-B first before routine morning rounds: reposition to left side, inspect "
                "sacral & incision skin integrity, log morning vitals, and confirm PT clearance before 08:30."
            ),
            rationale="Prevents pressure injury and keeps post-op hip rehab session on schedule.",
            action_target={
                "screen": "rounding",
                "resident_id": "oconnor",
                "resident_modal_tab": "checkin",
                "cta": "Open Bedside Check-In",
            },
            already_resolved=oc_done,
            resolved_note="Bedside check-in logged this shift." if oc_done else "",
        )

        wa_sbar = washington.get("sbar", {})
        _add(
            rec_id="rec-alvarez-2",
            rank=2,
            priority="HIGH",
            category="Respiratory Watch",
            title="Recheck Low Resting SpO2 (92%) & Elevated BP",
            subject="Eleanor Washington • Rm 209-A (Oak Ridge Wing)",
            clinical_facts=(
                f"Morning SpO2 recorded at {washington.get('vitals', {}).get('spo2', '92%')} on 2L nasal cannula "
                f"with BP {washington.get('vitals', {}).get('bp', '148/90')} (COPD, CKD Stage 2)."
            ),
            ai_recommendation=(
                "Verify oxygen tubing flow at 2L/min, auscultate bilateral lung fields, and prepare a brief "
                "SBAR call to Dr. Patel if repeat SpO2 remains ≤ 92%."
            ),
            rationale="Early respiratory escalation reduces avoidable ER transfers in COPD residents.",
            action_target={
                "screen": "handoff",
                "resident_id": "washington",
                "cta": "Open Shift Handoff",
            },
            already_resolved=bool(wa_sbar.get("reviewed")),
            resolved_note="SBAR reviewed and signed." if wa_sbar.get("reviewed") else "",
        )

        miller_due = sum(
            1 for m in miller.get("medications", []) if str(m.get("status") or "").lower() in ("due", "prn_check")
        )
        _add(
            rec_id="rec-alvarez-3",
            rank=3,
            priority="HIGH",
            category="Pre-Med Safety Parameters",
            title="Verify Weight & Hold Parameters Before 08:00 Med Pass",
            subject="Arthur Miller • Rm 204-A (Oak Ridge Wing)",
            clinical_facts=(
                "Mild bilateral ankle edema noted at 05:30; weight +1.4 lb since Tuesday (CHF, HTN). "
                f"{miller_due} morning medication(s) scheduled for 08:00 (Metoprolol 25 mg, Furosemide 20 mg)."
            ),
            ai_recommendation=(
                "Confirm morning standing weight and verify apical HR ≥ 60 bpm & SBP ≥ 100 mmHg before "
                "administering 08:00 Metoprolol 25 mg and Furosemide 20 mg PO."
            ),
            rationale="Order holds Metoprolol for HR < 60 or SBP < 100; tracks fluid retention trend.",
            action_target={
                "screen": "emar",
                "resident_id": "miller",
                "cta": "Open Med Pass (eMAR)",
            },
            already_resolved=miller_due == 0,
            resolved_note="Morning eMAR medications completed." if miller_due == 0 else "",
        )

        open_quincy = sum(
            1
            for s in state.get("facility_schedule", {}).get("staff_shifts", [])
            if s.get("home_id") == "quincy" and str(s.get("status") or "").lower().startswith("open")
        )
        _add(
            rec_id="rec-alvarez-4",
            rank=4,
            priority="PRIORITY",
            category="Unit Readiness & Aspiration Safety",
            title="Dysphagia Tray Check & Evening Shift Handoff Prep",
            subject=f"Robert Kowalski (Rm 206-B) & Quincy Unit ({open_quincy} open shift)",
            clinical_facts=(
                f"Robert Kowalski ({kowalski.get('primary_dx', 'CVA Dysphagia')}) requires nectar-thick liquids "
                f"at meals. Quincy currently has {open_quincy} open shift(s) on today's schedule."
            ),
            ai_recommendation=(
                "Verify nectar-thick liquid bedside signage at Room 206-B before meal tray delivery and finalize "
                "your SBAR notes ahead of the 15:00 handoff to Evening Charge Nurse David Kim, RN."
            ),
            rationale="Prevents aspiration events and keeps the 15:00 Day-to-Evening handoff seamless.",
            action_target={
                "screen": "handoff",
                "resident_id": "kowalski",
                "cta": "Open Shift Handoff",
            },
        )

    elif pid == "nurse_kim":
        # Incoming Evening Charge Nurse at the EXACT SAME Quincy Oak Ridge Wing — reflects LIVE Day-Shift state!
        quincy_res = [r for r in state.get("residents", []) if r.get("home_id") == "quincy"]
        reviewed_day = sum(1 for r in quincy_res if r.get("sbar", {}).get("reviewed"))
        unread_day = len(quincy_res) - reviewed_day
        miller = rmap.get("miller", {})
        washington = rmap.get("washington", {})
        oconnor = rmap.get("oconnor", {})
        miller_due = sum(
            1 for m in miller.get("medications", []) if str(m.get("status") or "").lower() in ("due", "prn_check")
        )
        oc_done = bool(oconnor.get("rounding", {}).get("badge_tone") == "success")

        _add(
            rec_id="rec-kim-1",
            rank=1,
            priority="URGENT" if unread_day > 0 else "HIGH",
            category="Day → Evening Shift Handoff (Quincy Oak Ridge)",
            title=f"Incoming Handoff from Maria Alvarez, RN ({reviewed_day}/{len(quincy_res)} SBARs Reviewed)",
            subject="Quincy Oak Ridge Wing & Skilled Rehab • 15:00 Shift Change",
            clinical_facts=(
                f"Day Charge Nurse Maria Alvarez, RN reviewed {reviewed_day} of {len(quincy_res)} Quincy SBARs "
                f"({unread_day} still open for evening review). Latest Arthur Miller situation: "
                f"{miller.get('sbar', {}).get('s', 'Monitoring bilateral ankle edema and morning diuretic response.')}"
            ),
            ai_recommendation=(
                "Walk the 5 Quincy Oak Ridge SBAR cards first with outgoing RN Maria Alvarez, verifying any "
                "new dictated notes on Arthur Miller (Rm 204-A) and Eleanor Washington (Rm 209-A) before starting 16:00 rounds."
            ),
            rationale="Guarantees zero dropped clinical details across the 15:00 Day-to-Evening transition.",
            action_target={
                "screen": "handoff",
                "resident_id": "miller",
                "cta": "Review Quincy SBARs",
            },
            already_resolved=unread_day == 0,
            resolved_note="All Quincy SBAR handoffs reviewed." if unread_day == 0 else "",
        )

        _add(
            rec_id="rec-kim-2",
            rank=2,
            priority="HIGH",
            category="Evening Respiratory & O2 Follow-Up",
            title="16:00 SpO2 Recheck & Evening BP Follow-Up",
            subject="Eleanor Washington • Rm 209-A (Oak Ridge Wing)",
            clinical_facts=(
                f"Latest recorded vitals from Day Shift: BP {washington.get('vitals', {}).get('bp', '148/90')}, "
                f"SpO2 {washington.get('vitals', {}).get('spo2', '92%')} on 2L NC. "
                f"Day SBAR status: {'Reviewed ✓' if washington.get('sbar', {}).get('reviewed') else 'Pending RN sign-off'}."
            ),
            ai_recommendation=(
                "Perform a 16:00 pulse oximetry and blood pressure recheck at Room 209-A and confirm whether "
                "daytime respiratory therapy or Dr. Patel follow-up orders were entered."
            ),
            rationale="Tracks evening oxygen stability in COPD before night hours.",
            action_target={
                "screen": "rounding",
                "resident_id": "washington",
                "resident_modal_tab": "checkin",
                "cta": "Open Bedside Vitals",
            },
        )

        _add(
            rec_id="rec-kim-3",
            rank=3,
            priority="HIGH",
            category="Post-Diuretic & Evening Med Pass Follow-Up",
            title="Evening Fluid Response & Med Pass Verification",
            subject="Arthur Miller (Rm 204-A) & Thomas O'Connor (Rm 212-B)",
            clinical_facts=(
                f"Arthur Miller has {miller_due} remaining scheduled med(s) in queue; "
                + (
                    "Thomas O'Connor's daytime turn & skin check was COMPLETED by Day Shift."
                    if oc_done
                    else "Thomas O'Connor's Q2H hip turn was NOT yet marked complete on Day Shift — check Room 212-B immediately."
                )
            ),
            ai_recommendation=(
                "Assess Arthur Miller's ankle edema and urine output following daytime Furosemide, and "
                "keep Thomas O'Connor on his scheduled Q2H evening repositioning cadence."
            ),
            rationale="Closes the loop on daytime medications and post-op turning schedule.",
            action_target={
                "screen": "emar" if miller_due > 0 else "rounding",
                "resident_id": "miller" if miller_due > 0 else "oconnor",
                "resident_modal_tab": "checkin",
                "cta": "Open Med Pass (eMAR)" if miller_due > 0 else "Open Bedside Check-In",
            },
        )

    elif pid == "nurse_mitchell":
        delgado = rmap.get("delgado", {})
        keller = rmap.get("keller", {})
        delgado_sbar = delgado.get("sbar", {})
        _add(
            rec_id="rec-mitchell-1",
            rank=1,
            priority="URGENT",
            category="24-Hour Medication Safety Conflict",
            title="Orthostatic BP Drop (-34 mmHg) After New Tamsulosin Order",
            subject='Raymond "Ray" Delgado • Rm 214-A (Memory Care Wing A)',
            clinical_facts=(
                "New Tamsulosin 0.4 mg PO started at 17:45 alongside active Carvedilol 12.5 mg BID. "
                "Standing BP dropped from 136/82 seated to 102/64 standing (-34 mmHg, HR 88); appeared unsteady."
            ),
            ai_recommendation=(
                "Draft RN SBAR alerting Dr. Patel to review Tamsulosin/Carvedilol interaction, consider "
                "holding morning Carvedilol pending MD order, and enforce 2-person assisted ambulation."
            ),
            rationale="Combined alpha-blocker + beta-blocker hypotension poses immediate fall & syncope risk.",
            action_target={
                "screen": "handoff",
                "resident_id": "delgado",
                "cta": "Review SBAR Conflict",
            },
            already_resolved=bool(delgado_sbar.get("reviewed")),
            resolved_note="RN SBAR conflict signed and provider notified." if delgado_sbar.get("reviewed") else "",
        )

        _add(
            rec_id="rec-mitchell-2",
            rank=2,
            priority="HIGH",
            category="38 CFR § 51.160 Weight Watch & Family Outreach",
            title="Confirmed -5.3% 28-Day Weight Loss & Spanish Family Update",
            subject='Raymond "Ray" Delgado • Family: Carmen Delgado (Español)',
            clinical_facts=(
                "Confirmed re-weigh at 161.0 lb (-9.0 lb / -5.3% over 28 days), crossing the 5.0% "
                "federal clinical trigger under 38 CFR § 51.160 / MDS 3.0 Section K."
            ),
            ai_recommendation=(
                "Review the dietitian's fortified nutrition plan and place a bilingual (EN ⇄ ES) clinical "
                "update call to Carmen Delgado once you approve the care summary."
            ),
            rationale="Keeps family informed in their preferred language and satisfies federal documentation.",
            action_target={
                "screen": "rounding",
                "resident_id": "delgado",
                "resident_modal_tab": "family",
                "cta": "Open Weight & Family Call",
            },
        )

        _add(
            rec_id="rec-mitchell-3",
            rank=3,
            priority="PRIORITY",
            category="Anticoagulant & Fall Prevention",
            title="Morning Bleeding / Bruising Check & Rate Control",
            subject=f"Dorothy Keller • Rm {keller.get('room', '205-A')} (Illinois Valley Wing)",
            clinical_facts=(
                f"Age 91 • {keller.get('primary_dx', 'Atrial Fibrillation, Mild CHF')}. "
                f"Latest vitals: BP {keller.get('vitals', {}).get('bp', '126/74')}, HR {keller.get('vitals', {}).get('hr', '72 bpm')}."
            ),
            ai_recommendation=(
                "Perform brief skin/bruising inspection during morning rounds, confirm absence of dizziness "
                "on rising, and verify sulfa allergy banner prior to medication administration."
            ),
            rationale="Routine high-reliability check for older adults on chronic anticoagulation.",
            action_target={
                "screen": "rounding",
                "resident_id": "keller",
                "resident_modal_tab": "overview",
                "cta": "Open Resident Profile",
            },
        )

    elif pid == "nurse_rostova":
        # Incoming Evening Nurse at LaSalle Memory Care Wing A — picks up Sarah Mitchell's Day Shift handoff!
        delgado = rmap.get("delgado", {})
        keller = rmap.get("keller", {})
        delgado_signed = bool(delgado.get("sbar", {}).get("reviewed"))

        _add(
            rec_id="rec-rostova-1",
            rank=1,
            priority="URGENT",
            category="Day → Evening Shift Handoff (LaSalle Memory Care)",
            title=(
                "Ray Delgado Evening Orthostatic BP & Bedtime Med Watch"
                if delgado_signed
                else "URGENT: Day Shift SBAR Conflict Still Unsigned for Ray Delgado"
            ),
            subject='Raymond "Ray" Delgado • Rm 214-A (Handoff from Sarah Mitchell, RN)',
            clinical_facts=(
                (
                    "Day RN Sarah Mitchell SIGNED the Tamsulosin/Carvedilol conflict SBAR and notified Dr. Patel. "
                    f"Latest BP: {delgado.get('vitals', {}).get('bp', '102/64')}, HR {delgado.get('vitals', {}).get('hr', '88 bpm')}."
                )
                if delgado_signed
                else "Day Shift 24-hour Tamsulosin/Carvedilol orthostatic BP conflict (-34 mmHg) has NOT yet been signed off. Review SBAR immediately with outgoing RN Sarah Mitchell."
            ),
            ai_recommendation=(
                "Obtain sitting and standing BP prior to evening medications, verify MD hold order status on "
                "Tamsulosin/Carvedilol, and keep 2-person assist & bed alarm active through evening hours."
            ),
            rationale="Evening dosing window carries highest risk of nocturnal orthostatic falls in memory care.",
            action_target={
                "screen": "handoff",
                "resident_id": "delgado",
                "cta": "Review Delgado SBAR",
            },
        )

        _add(
            rec_id="rec-rostova-2",
            rank=2,
            priority="HIGH",
            category="Evening Nutrition & Family Follow-Up",
            title="Dinner Intake Monitoring & Carmen Delgado Call Status",
            subject='Raymond "Ray" Delgado • Weight Watch (-5.3% / 28d)',
            clinical_facts=(
                "Tracking 161.0 lb confirmed re-weigh (-9.0 lb / 28 days) with dietitian fortified meal plan "
                "(prefers chicken soup & black coffee; right-ear hearing aid)."
            ),
            ai_recommendation=(
                "Record percentage of dinner meal and oral fluids consumed at 18:00 and confirm whether wife "
                "Carmen Delgado received her bilingual Spanish update today."
            ),
            rationale="Ensures evening intake matches nutrition plan and keeps family aligned.",
            action_target={
                "screen": "rounding",
                "resident_id": "delgado",
                "resident_modal_tab": "family",
                "cta": "Open Weight & Family Tab",
            },
        )

        _add(
            rec_id="rec-rostova-3",
            rank=3,
            priority="PRIORITY",
            category="Evening Safety Check",
            title="Evening Vitals & Nighttime Fall Precautions",
            subject=f"Dorothy Keller • Rm {keller.get('room', '205-A')} (Illinois Valley Wing)",
            clinical_facts=(
                f"Stable on Day Shift (BP {keller.get('vitals', {}).get('bp', '126/74')}, SpO2 {keller.get('vitals', {}).get('spo2', '97%')})."
            ),
            ai_recommendation=(
                "Complete routine evening vitals check and confirm call light & low bed lock before 21:00 quiet hours."
            ),
            rationale="Standard preventive safety round for atrial fibrillation & anticoagulant monitoring.",
            action_target={
                "screen": "rounding",
                "resident_id": "keller",
                "resident_modal_tab": "checkin",
                "cta": "Open Bedside Vitals",
            },
        )

    elif pid == "admin_hayes":
        apps = state.get("admissions_applications", [])
        pending_apps = [
            a for a in apps if a.get("stage") in ("PACKET_SUBMITTED", "ADJUTANT_REVIEW", "ARC_CLINICAL_REVIEW")
        ]
        offered_apps = [a for a in apps if a.get("stage") == "BED_OFFERED"]
        bill_paused = benefit_alert.get("billing_status") == "PAUSED_NOTICE_QUEUED"

        _add(
            rec_id="rec-admin-1",
            rank=1,
            priority="URGENT",
            category="Multi-Home Admissions Pipeline",
            title=f"Advance {len(pending_apps)} Pending Packets & {len(offered_apps)} Active Bed Offer(s)",
            subject="Statewide Admissions Queue • IL 497-0290 / 497-0462",
            clinical_facts=(
                f"Currently tracking {len(apps)} multi-home application packets across all 5 homes: "
                f"{len(pending_apps)} awaiting Adjutant/ARC verification and {len(offered_apps)} with active bed offers."
            ),
            ai_recommendation=(
                "Verify DD-214 & VA Form 10-10EZ attachments on pending submissions, confirm family receipt of "
                "open bed offers, and advance eligible applications in the Home Admissions Queue."
            ),
            rationale="Speeds veteran move-ins while ensuring statutory eligibility verification before admission.",
            action_target={
                "screen": "intake",
                "intake_view": "queue",
                "cta": "Open Admissions Queue",
            },
        )

        _add(
            rec_id="rec-admin-2",
            rank=2,
            priority="HIGH",
            category="38 CFR § 51.41 Billing Protection",
            title="Verify $0 Maintenance Fee Protection for 70%+ Service-Connected Veteran",
            subject="Raymond Delgado • VA Rating 70%+ Exemption Review",
            clinical_facts=(
                "Status: "
                + ("Billing hold active & written confirmation queued." if bill_paused else "Eligibility alert flagged 70%+ VA disability award; awaiting administrative hold verification.")
            ),
            ai_recommendation=(
                "Verify VA award letter on file and route the 38 CFR § 51.41 $0/month maintenance fee hold "
                "notice to Director Prince for authorization."
            ),
            rationale="Protects qualifying veteran families from erroneous monthly maintenance charges.",
            action_target={
                "screen": "home",
                "cta": "Verify 38 CFR § 51.41 Hold",
            },
            already_resolved=bill_paused,
            resolved_note="Billing pause authorized and family notice queued." if bill_paused else "",
        )

        _add(
            rec_id="rec-admin-3",
            rank=3,
            priority="PRIORITY",
            category="Family Visits & Adjutant Tours",
            title=f"Coordinate {schedule_summary.get('total_visits', 0)} Scheduled Visits, Tours & Move-Ins",
            subject="All 5 Illinois Veterans' Homes • Guest & Family Desk",
            clinical_facts=(
                f"{schedule_summary.get('checked_in_visits', 0)} of {schedule_summary.get('total_visits', 0)} "
                "scheduled visits/tours checked in today across the 5 homes."
            ),
            ai_recommendation=(
                "Confirm interpreter availability for bilingual family tours and prepare welcome admission "
                "folders ahead of afternoon arrivals."
            ),
            rationale="Ensures warm, accessible onboarding for veteran families.",
            action_target={
                "screen": "schedule",
                "schedule_tab": "visits",
                "cta": "Open Visits & Tours",
            },
        )

    elif pid == "exec_prince":
        homes = state.get("homes", [])
        total_occ = sum(h["occupied"] for h in homes)
        total_cap = sum(h["capacity"] for h in homes)
        occ_pct = round((total_occ / total_cap) * 100, 1) if total_cap else 0.0
        open_shifts = schedule_summary.get("open_shifts", 0)
        bill_paused = benefit_alert.get("billing_status") == "PAUSED_NOTICE_QUEUED"
        located = binder_dict.get("located_count", 6)
        total_items = binder_dict.get("total_items", 11)

        home_occ_bits = []
        watch_homes = []
        for h in homes:
            hpct = round((int(h["occupied"]) / int(h["capacity"])) * 100.0, 1) if int(h["capacity"]) else 0.0
            cushion = int(h["occupied"]) - int((int(h["capacity"]) * 0.90) + 0.9999)
            short_lbl = str(h["short_name"]).replace(" Home", "")
            home_occ_bits.append(f"{short_lbl} ({hpct}%)")
            if cushion <= 2:
                watch_homes.append(f"{short_lbl} (+{max(cushion, 0)} bed)")

        _add(
            rec_id="rec-exec-1",
            rank=1,
            priority="URGENT",
            category="Federal Per-Diem 90% Floor & Occupancy",
            title=f"Statewide Occupancy at {occ_pct}% ({total_occ}/{total_cap}) — Protect 90% Floor",
            subject="All 5 Illinois Veterans' Homes • Occupancy & Waitlist Conversion",
            clinical_facts=(
                ", ".join(home_occ_bits)
                + " remain above the 90% federal per-diem target"
                + (f", with {', '.join(watch_homes)} closest to threshold." if watch_homes else ".")
            ),
            ai_recommendation=(
                "Direct Admissions teams at Chicago and Anna to prioritize ARC-cleared waitlist offers this "
                "week so every facility maintains a ≥ 2% buffer above the 90% per-diem floor."
            ),
            rationale="Preserves maximum federal VA per-diem reimbursement across all 5 state homes.",
            action_target={
                "screen": "executive",
                "exec_tab": "analytics",
                "cta": "View Occupancy Charts",
            },
        )

        _add(
            rec_id="rec-exec-2",
            rank=2,
            priority="HIGH",
            category="Statewide Nurse Staffing",
            title=f"Authorize Regional Float Pool for {open_shifts} Open Shift(s)",
            subject="Quincy, Manteno & Chicago • Wednesday Shift Coverage",
            clinical_facts=(
                f"{schedule_summary.get('filled_shifts', 0)}/{schedule_summary.get('total_shifts', 0)} "
                f"shifts filled ({open_shifts} open across Wednesday evening/night slots)."
            ),
            ai_recommendation=(
                "Review float coverage recommendations on the 5-Home Schedule and approve cross-home "
                "float deployment before 14:00 to avoid agency staffing costs."
            ),
            rationale="Maintains 96%+ RN/CNA coverage using internal state float clinicians first.",
            action_target={
                "screen": "schedule",
                "schedule_home_filter": "all",
                "cta": "Open 5-Home Schedule",
            },
            already_resolved=open_shifts == 0,
            resolved_note="All shifts covered across all 5 homes." if open_shifts == 0 else "",
        )

        _add(
            rec_id="rec-exec-3",
            rank=3,
            priority="HIGH",
            category="Governance, Billing & VA Survey Readiness",
            title=f"VA Survey Binder ({located}/{total_items}) & 38 CFR § 51.41 Billing Sign-Off",
            subject="Statewide Compliance & Family Billing Safeguard",
            clinical_facts=(
                f"Survey Binder currently holds {located} of {total_items} verified inspection artifacts; "
                "38 CFR § 51.41 family billing hold is "
                + ("ACTIVE." if bill_paused else "awaiting Director authorization.")
            ),
            ai_recommendation=(
                "Review and authorize the 38 CFR § 51.41 billing hold for qualifying 70%+ service-connected "
                "residents and track remaining survey binder sign-offs."
            ),
            rationale="Ensures zero compliance findings during unannounced VA & IDPH inspections.",
            action_target={
                "screen": "executive",
                "exec_tab": "compliance",
                "cta": "Open Governance & Survey",
            },
            already_resolved=bill_paused and located >= total_items,
            resolved_note="Billing hold approved and binder complete." if (bill_paused and located >= total_items) else "",
        )

    return recs


def build_auth_session_payload(
    state: dict[str, Any],
    schedule_summary: dict[str, Any],
    benefit_alert: dict[str, Any],
    binder_dict: dict[str, Any],
    profile_id: str | None = None,
) -> dict[str, Any]:
    """Return full serialized auth_session block for `/api/valorcare/state`."""
    auth = ensure_auth_state(state)
    active = get_profile(profile_id or auth["active_profile_id"])
    recs = _build_recommendations_for_profile(
        profile=active,
        state=state,
        schedule_summary=schedule_summary,
        benefit_alert=benefit_alert,
        binder_dict=binder_dict,
    )
    checkin_record = auth["shift_checkins"].get(active["id"])
    pending_count = sum(1 for r in recs if r["decision_status"] == "pending" and not r["already_resolved"])
    approved_count = sum(1 for r in recs if r["decision_status"] in ("approved", "modified"))
    declined_count = sum(1 for r in recs if r["decision_status"] == "declined")

    # Compute per-profile scoped badge counts so switching users immediately adapts badges
    residents = state.get("residents", [])
    if active["role_group"] == "public":
        scoped_res: list[dict[str, Any]] = []
    elif active["home_id"] == "all":
        scoped_res = residents
    elif active["role_group"] == "family":
        scoped_res = [r for r in residents if r["id"] == active.get("family_resident_id")]
    elif active["role_group"] == "admin":
        scoped_res = residents
    else:
        scoped_res = [r for r in residents if r.get("home_id") == active["home_id"]]

    scoped_sbars = sum(1 for r in scoped_res if not r.get("sbar", {}).get("reviewed"))
    scoped_meds = sum(
        sum(1 for m in r.get("medications", []) if str(m.get("status") or "").lower() in ("due", "prn_check"))
        for r in scoped_res
    )
    scoped_shifts_open = sum(
        1
        for s in state.get("facility_schedule", {}).get("staff_shifts", [])
        if str(s.get("status") or "").lower().startswith("open")
        and (active["home_id"] in ("all",) or active["role_group"] == "admin" or s.get("home_id") == active["home_id"])
    )

    return {
        "active_profile": active,
        "profiles": DEMO_LOGIN_PROFILES,
        "checked_in": bool(checkin_record),
        "checked_in_at": checkin_record["checked_in_at"] if checkin_record else "",
        "shift_checkins": auth["shift_checkins"],
        "recommendations": recs,
        "recommendation_summary": {
            "total": len(recs),
            "pending": pending_count,
            "approved": approved_count,
            "declined": declined_count,
            "autonomous_actions_taken": 0,
        },
        "human_decision_audit": auth["human_decision_audit"][:20],
        "scoped_badges": {
            "residents_count": len(scoped_res),
            "unread_sbar_count": scoped_sbars,
            "meds_due_count": scoped_meds,
            "open_shifts_count": scoped_shifts_open,
        },
    }


def switch_active_profile(state: dict[str, Any], profile_id: str, persist_global: bool = False) -> dict[str, Any]:
    prof = get_profile(profile_id)
    if persist_global:
        auth = ensure_auth_state(state)
        auth["active_profile_id"] = prof["id"]
    msg = (
        "Switched to Unauthenticated Public Admissions Portal — no login required."
        if prof["role_group"] == "public"
        else f"Signed in as {prof['name']} ({prof['role_label']} • {prof['home_name']})."
    )
    return {
        "ok": True,
        "profile": prof,
        "message": msg,
    }


def perform_shift_checkin(state: dict[str, Any], profile_id: str | None = None) -> dict[str, Any]:
    auth = ensure_auth_state(state)
    pid = profile_id or auth["active_profile_id"]
    prof = get_profile(pid)
    now_label = datetime.now(_CHICAGO_TZ).strftime("%H:%M CST")
    record = {
        "profile_id": prof["id"],
        "name": prof["name"],
        "role_label": prof["role_label"],
        "home_id": prof["home_id"],
        "home_name": prof["home_name"],
        "unit_label": prof["unit_label"],
        "checked_in_at": now_label,
    }
    auth["shift_checkins"][prof["id"]] = record
    auth["human_decision_audit"].insert(
        0,
        {
            "timestamp": now_label,
            "actor": prof["name"],
            "role": prof["role_label"],
            "action": "SHIFT_CHECKIN",
            "title": f"Checked in for {prof['shift_label']} ({prof['home_name']})",
            "note": "Pre-rounds priorities surfaced for clinician review.",
        },
    )
    return {
        "ok": True,
        "checkin": record,
        "message": f"{prof['name']} checked in at {now_label}. Top shift priorities ready for your review.",
    }


def record_recommendation_decision(
    state: dict[str, Any],
    recommendation_id: str,
    decision: str,
    human_note: str = "",
    profile_id: str | None = None,
) -> dict[str, Any]:
    norm = decision.strip().lower()
    if norm not in ("approved", "modified", "declined", "pending"):
        raise ValueError("decision must be one of: approved, modified, declined, pending")
    auth = ensure_auth_state(state)
    pid = profile_id or auth["active_profile_id"]
    prof = get_profile(pid)
    now_label = datetime.now(_CHICAGO_TZ).strftime("%H:%M CST")

    if prof["role_group"] == "nurse" and prof["id"] not in auth["shift_checkins"]:
        auth["shift_checkins"][prof["id"]] = {
            "profile_id": prof["id"],
            "name": prof["name"],
            "role_label": prof["role_label"],
            "home_id": prof["home_id"],
            "home_name": prof["home_name"],
            "unit_label": prof["unit_label"],
            "checked_in_at": now_label,
        }

    if norm == "pending":
        auth["recommendation_decisions"].pop(recommendation_id, None)
        return {"ok": True, "decision": "pending", "message": "Recommendation returned to pending review."}

    clean_note = human_note.strip()
    if norm == "modified" and not clean_note:
        raise ValueError("Please enter your clinical/administrative override note when modifying a recommendation.")

    entry = {
        "recommendation_id": recommendation_id,
        "status": norm,
        "decided_by": prof["name"],
        "decided_role": prof["role_label"],
        "decided_at": now_label,
        "human_note": clean_note,
    }
    auth["recommendation_decisions"][recommendation_id] = entry

    label_map = {
        "approved": "APPROVED_BY_HUMAN",
        "modified": "OVERRIDDEN_BY_HUMAN",
        "declined": "DECLINED_BY_HUMAN",
    }
    auth["human_decision_audit"].insert(
        0,
        {
            "timestamp": now_label,
            "actor": prof["name"],
            "role": prof["role_label"],
            "action": label_map[norm],
            "title": f"Recommendation {recommendation_id} — {norm.title()}",
            "note": clean_note or f"Explicit staff sign-off recorded by {prof['name']}.",
        },
    )
    return {
        "ok": True,
        "decision": entry,
        "message": f"Recorded human decision ({norm}) by {prof['name']} at {now_label}.",
    }
