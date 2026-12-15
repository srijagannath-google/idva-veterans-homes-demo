"""Pure deterministic clinical, fiscal, privacy, and RBAC rules engine.

Zero LLM inference runs inside this module. Every threshold, window, suppression,
and sign-off gate is deterministic, auditable, and parameterized by explicit `story_now`.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from app.models import (
    SYNTHETIC_DATA_LABEL,
    BedsideConflictResult,
    HomeUnitMetric,
    MedicationVerifyFlag,
    RBACPolicyDecision,
    ResidentOverlayState,
    RoleType,
    SBARSignRequest,
    SurveyBinderResult,
    SurveyEvidenceItem,
    WeightAlertResult,
)

# Formulary hard safety ceilings (mg per single oral dose)
FORMULARY_MAX_SINGLE_DOSE_MG: dict[str, float] = {
    "carvedilol": 50.0,
    "lisinopril": 40.0,
    "donepezil": 23.0,
    "tamsulosin": 0.8,
}

OCR_CONFIDENCE_THRESHOLD = 0.85

HIGH_RISK_PHRASE_PATTERNS: list[tuple[str, str]] = [
    ("slightly unsteady walking to the restroom", r"unsteady\s+walking\s+to\s+the\s+restroom|slightly\s+unsteady"),
    ("orthostatic dizziness / lightheadedness", r"lightheaded|dizz(?:y|iness)|orthostatic"),
    ("fall or near-fall", r"\bfell\b|\bfall\b|near[- ]fall"),
    ("chest pain or shortness of breath", r"chest\s+pain|shortness\s+of\s+breath|dyspnea"),
]

NO_MED_CHANGE_REGEX = re.compile(
    r"\bno\s+(?:new\s+)?med(?:ication)?\s+changes?\b|\bno\s+changes?\s+to\s+meds?\b",
    re.IGNORECASE,
)


def parse_dose_mg(dose_text: str) -> float | None:
    """Extract numeric mg value from an OCR dose string, handling smudged spaces."""
    cleaned = dose_text.strip().replace(",", "")
    # Detect split digits caused by a smudged decimal point, e.g., "12 5 mg"
    if re.search(r"\b\d+\s+\d+\s*mg\b", cleaned, re.IGNORECASE):
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*mg\b", cleaned, re.IGNORECASE)
    if not m:
        return None
    return float(m.group(1))


def evaluate_medication_ocr(
    drug: str,
    extracted_dose_text: str | None,
    ocr_confidence: float | None,
) -> MedicationVerifyFlag:
    """Apply deterministic OCR confidence + formulary safety ceiling checks (no fabricated defaults)."""
    reasons: list[str] = []
    if not extracted_dose_text or not extracted_dose_text.strip():
        return MedicationVerifyFlag(
            drug=drug,
            extracted_dose_text=extracted_dose_text,
            parsed_dose_mg=None,
            ocr_confidence=round(ocr_confidence, 3) if ocr_confidence is not None else None,
            flagged=True,
            severity="NOT_FOUND",
            reasons=[f"No '{drug}' dose line extracted by OCR — inspect original Page 2 fax scan manually."],
            recommended_action=(
                "Hold order staging · RN/Pharmacist must inspect original Page 2 scan directly."
            ),
        )

    parsed_mg = parse_dose_mg(extracted_dose_text)
    drug_key = drug.strip().lower()

    if ocr_confidence is None:
        reasons.append(
            "OCR engine did not report a line confidence score — visual scan verification required"
        )
    elif ocr_confidence < OCR_CONFIDENCE_THRESHOLD:
        reasons.append(
            f"OCR confidence {ocr_confidence:.2f} is below safety threshold {OCR_CONFIDENCE_THRESHOLD:.2f}"
        )

    if parsed_mg is None:
        reasons.append(
            f"Ambiguous decimal/spacing in extracted dose '{extracted_dose_text}' — inspect original scan crop"
        )
    else:
        max_mg = FORMULARY_MAX_SINGLE_DOSE_MG.get(drug_key)
        if max_mg is not None and parsed_mg > max_mg:
            reasons.append(
                f"Extracted dose {parsed_mg:g} mg exceeds {drug} formulary ceiling ({max_mg:g} mg) — likely missing decimal point"
            )

    flagged = bool(reasons)
    return MedicationVerifyFlag(
        drug=drug,
        extracted_dose_text=extracted_dose_text,
        parsed_dose_mg=parsed_mg,
        ocr_confidence=round(ocr_confidence, 3) if ocr_confidence is not None else None,
        flagged=flagged,
        severity="VERIFY_AGAINST_SCAN" if flagged else "CLEAR",
        reasons=reasons,
        recommended_action=(
            "Hold order staging · RN/Pharmacist must inspect cropped fax image and confirm exact dose (e.g., 12.5 mg PO BID)."
            if flagged
            else "Dose within expected formulary range; verify during standard admission reconciliation."
        ),
    )


def evaluate_bedside_conflict(
    transcript_text: str,
    draft_text: str,
    emar_24h: list[dict[str, Any]],
    vitals_24h: list[dict[str, Any]],
    story_now: str,
) -> BedsideConflictResult:
    """Cross-check RN bedside dictation against 24h eMAR orders and orthostatic vitals."""
    now_dt = datetime.fromisoformat(story_now)
    window_start = now_dt - timedelta(hours=24)

    matched_emar: list[dict[str, Any]] = []
    for order in emar_24h:
        offset_h = order.get("started_offset_hours")
        recorded_at_str = order.get("started_at")
        if recorded_at_str:
            order_dt = datetime.fromisoformat(recorded_at_str)
        elif offset_h is not None:
            order_dt = now_dt + timedelta(hours=float(offset_h))
        else:
            continue
        is_recent_new = (
            window_start <= order_dt <= now_dt
            and str(order.get("status", "")).upper() == "NEW_ORDER"
        )
        if is_recent_new:
            enriched = dict(order)
            enriched["computed_timestamp"] = order_dt.isoformat()
            matched_emar.append(enriched)

    matched_vitals: list[dict[str, Any]] = []
    for vital in vitals_24h:
        offset_h = vital.get("recorded_offset_hours")
        recorded_at_str = vital.get("recorded_at")
        if recorded_at_str:
            vital_dt = datetime.fromisoformat(recorded_at_str)
        elif offset_h is not None:
            vital_dt = now_dt + timedelta(hours=float(offset_h))
        else:
            continue
        sys_drop = int(vital.get("systolic_drop_mmhg", 0))
        if window_start <= vital_dt <= now_dt and sys_drop >= 20:
            enriched = dict(vital)
            enriched["computed_timestamp"] = vital_dt.isoformat()
            matched_vitals.append(enriched)

    said_no_med_changes = bool(NO_MED_CHANGE_REGEX.search(transcript_text or ""))
    conflict_detected = bool(
        (said_no_med_changes and matched_emar) or (matched_emar and matched_vitals)
    )

    banner_parts: list[str] = []
    if conflict_detected:
        if matched_emar:
            first_med = matched_emar[0]
            banner_parts.append(
                f"NEW eMAR order within 24h: {first_med['drug']} {first_med['dose']} started {first_med.get('display_time', 'today')}"
            )
        if matched_vitals:
            first_vit = matched_vitals[0]
            banner_parts.append(
                f"Orthostatic BP drop at {first_vit.get('display_time', 'earlier today')}: "
                f"{first_vit['seated_bp_sys']}/{first_vit['seated_bp_dia']} → "
                f"{first_vit['standing_bp_sys']}/{first_vit['standing_bp_dia']} (-{first_vit['systolic_drop_mmhg']} mmHg)"
            )
        if said_no_med_changes:
            banner_parts.append(
                "Dictation stated 'no new medication changes' — high fall-risk mismatch flagged for RN review"
            )

    # Deterministic span-coverage omission guard
    required_phrases: list[str] = []
    missing_phrases: list[str] = []
    t_lower = (transcript_text or "").lower()
    d_lower = (draft_text or "").lower()
    for label, pattern in HIGH_RISK_PHRASE_PATTERNS:
        if re.search(pattern, t_lower, re.IGNORECASE):
            required_phrases.append(label)
            if draft_text and not re.search(pattern, d_lower, re.IGNORECASE):
                missing_phrases.append(label)

    return BedsideConflictResult(
        story_now=now_dt.isoformat(),
        conflict_detected=conflict_detected,
        conflict_banner=" · ".join(banner_parts),
        matched_emar_orders=matched_emar,
        matched_orthostatic_vitals=matched_vitals,
        required_safety_phrases=required_phrases,
        missing_from_draft=missing_phrases,
        span_coverage_passed=len(missing_phrases) == 0,
    )


def validate_sbar_signoff(
    req: SBARSignRequest,
    conflict: BedsideConflictResult,
) -> tuple[bool, list[str]]:
    """Hard clinical safety gate before an RN can sign & file the SBAR note."""
    errors: list[str] = []
    if not req.rn_assessment.strip():
        errors.append("RN Assessment is blank — clinician must enter clinical assessment (AI never fabricates Assessment).")
    if not req.rn_recommendation.strip():
        errors.append("RN Recommendation is blank — clinician must enter clinical recommendation.")
    if not req.provider_notified_name.strip():
        errors.append("Provider Notified Name is required before sign-off.")
    if not req.provider_notified_time.strip():
        errors.append("Provider Notification Time is required before sign-off.")
    if conflict.conflict_detected and not req.conflict_acknowledged:
        errors.append(
            "Active eMAR / orthostatic BP safety conflict must be explicitly acknowledged before signing."
        )
    if not conflict.span_coverage_passed:
        errors.append(
            f"Omission guard blocked sign-off — high-risk safety phrase missing from draft: {', '.join(conflict.missing_from_draft)}"
        )
    return (len(errors) == 0, errors)


def evaluate_weight_loss_30d(
    weight_rows: list[dict[str, Any]],
    story_now: str,
    resident_id: str = "res-ray-delgado-001",
) -> WeightAlertResult:
    """Evaluate 38 CFR § 51.160 / MDS 3.0 Section K (>=5.0% unintended weight loss in <=30 days)."""
    now_dt = datetime.fromisoformat(story_now)
    cutoff_dt = now_dt - timedelta(days=30)

    normalized: list[tuple[datetime, float, bool]] = []
    for row in weight_rows:
        if row.get("recorded_at"):
            dt = datetime.fromisoformat(str(row["recorded_at"]))
            # Align timezone awareness with story_now
            if dt.tzinfo is None and now_dt.tzinfo is not None:
                dt = dt.replace(tzinfo=now_dt.tzinfo)
            elif dt.tzinfo is not None and now_dt.tzinfo is None:
                dt = dt.replace(tzinfo=None)
        elif "days_ago" in row:
            dt = now_dt - timedelta(days=int(row["days_ago"]))
        else:
            continue
        if cutoff_dt <= dt <= now_dt:
            normalized.append((dt, float(row["weight_lb"]), bool(row.get("reweigh_confirmed", False))))

    if len(normalized) < 2:
        return WeightAlertResult(
            resident_id=resident_id,
            baseline_date=now_dt.date().isoformat(),
            baseline_weight_lb=0.0,
            latest_date=now_dt.date().isoformat(),
            latest_weight_lb=0.0,
            delta_lb=0.0,
            pct_change=0.0,
            window_days=0,
            reweigh_confirmed=False,
            triggered=False,
            recommended_actions=["At least two weight measurements within 30 days are required."],
        )

    normalized.sort(key=lambda item: item[0])
    base_dt, base_wt, _ = normalized[0]
    latest_dt, latest_wt, latest_reweigh = normalized[-1]
    delta_lb = round(latest_wt - base_wt, 1)
    pct_change = round(((latest_wt - base_wt) / base_wt) * 100.0, 1)
    window_days = max((latest_dt.date() - base_dt.date()).days, 0)

    meets_threshold = pct_change <= -5.0
    triggered = bool(meets_threshold and latest_reweigh)

    actions: list[str] = []
    if triggered:
        actions = [
            "Notify Registered Dietitian for calorie/protein & preferred-food fortification review",
            "Place warm family outreach call to Carmen Delgado in Spanish (non-clinical wellness update)",
            "Queue MDS 3.0 Section K review and physician notification per 38 CFR § 51.160",
        ]
    elif meets_threshold and not latest_reweigh:
        actions = [
            "Hold escalation — confirm reading with calibrated re-weigh before triggering Section K alert."
        ]
    else:
        actions = ["Within 30-day stability band; continue routine weekly weights."]

    return WeightAlertResult(
        resident_id=resident_id,
        baseline_date=base_dt.date().isoformat(),
        baseline_weight_lb=base_wt,
        latest_date=latest_dt.date().isoformat(),
        latest_weight_lb=latest_wt,
        delta_lb=delta_lb,
        pct_change=pct_change,
        window_days=window_days,
        reweigh_confirmed=latest_reweigh,
        triggered=triggered,
        recommended_actions=actions,
    )


def build_survey_binder(
    resident_seed: dict[str, Any],
    overlay: ResidentOverlayState,
) -> SurveyBinderResult:
    """Assemble deterministic 11-item federal VA survey binder from baseline + live overlay."""
    dynamic_flags = {
        "intake_med_confirmed": overlay.intake_med_confirmed,
        "sbar_signed": overlay.sbar_signed,
        "family_call_logged": overlay.family_call_logged,
    }

    items: list[SurveyEvidenceItem] = []
    for raw in resident_seed.get("baseline_survey_evidence", []):
        dyn_key = raw.get("dynamic_key")
        if dyn_key:
            is_located = bool(dynamic_flags.get(dyn_key, False))
            is_live_item = True
        else:
            is_located = bool(raw.get("present", False))
            is_live_item = False
        items.append(
            SurveyEvidenceItem(
                id=raw["id"],
                cfr=raw["cfr"],
                title=raw["title"],
                status="LOCATED" if is_located else "PENDING",
                source=raw["source"],
                is_live_session_item=is_live_item,
            )
        )

    located_count = sum(1 for it in items if it.status == "LOCATED")
    pending_count = len(items) - located_count

    return SurveyBinderResult(
        resident_id=resident_seed["resident_id"],
        resident_name=resident_seed["full_name"],
        total_items=len(items),
        located_count=located_count,
        pending_count=pending_count,
        items=items,
        status_headline=f"{located_count} of {len(items)} items located · {pending_count} items still pending",
    )


def compute_home_metrics(raw_home_units: list[dict[str, Any]]) -> list[HomeUnitMetric]:
    """Compute governed five-home executive metrics matching BigQuery v_five_home_executive_summary."""
    metrics: list[HomeUnitMetric] = []
    for row in raw_home_units:
        cap = int(row["recognized_capacity"])
        occ = int(row["current_occupied"])
        occ_pct = round((occ / cap) * 100.0, 1) if cap > 0 else 0.0
        care_track = row["care_track"]
        floor_pct = 90.0 if care_track == "LTC" else 85.0
        if care_track == "LTC" and occ_pct >= 90.0:
            rule_status = "ABOVE_90_FLOOR"
        elif care_track == "DOMICILIARY":
            rule_status = "DOMICILIARY_96HR_RULE"
        else:
            rule_status = "WATCH_FLOOR"

        sched = int(row["scheduled_shifts_14d"])
        req = int(row["required_shifts_14d"])
        open_shifts = max(req - sched, 0)
        cov_pct = round((sched / req) * 100.0, 1) if req > 0 else 0.0
        small_cell = int(row["assigned_staff_small_cell"])
        suppressed = small_cell < 5

        metrics.append(
            HomeUnitMetric(
                home_id=row["home_id"],
                home_name=row["home_name"],
                region_label=row["region_label"],
                care_track=care_track,
                recognized_capacity=cap,
                current_occupied=occ,
                occupancy_pct=occ_pct,
                per_diem_floor_pct=floor_pct,
                absence_rule_status=rule_status,
                hospital_absence_days_mtd=int(row["hospital_absence_days_mtd"]),
                veteran_mix_pct=float(row["veteran_mix_pct"]),
                scheduled_shifts_14d=sched,
                required_shifts_14d=req,
                open_shifts_14d=open_shifts,
                shift_coverage_pct=cov_pct,
                call_off_rate_suppressed=None if suppressed else float(row["call_off_rate_raw"]),
                cell_suppressed_k5=suppressed,
                va_forms_pending_day10=int(row["va_forms_pending_day10"]),
                pending_5141_count=int(row["pending_5141_count"]),
                data_label=row.get("data_label", SYNTHETIC_DATA_LABEL),
            )
        )
    return metrics


def evaluate_rbac_policy(role: RoleType) -> RBACPolicyDecision:
    """Enforce role-boundary data walls across Director, DON, and Business Office personas."""
    if role == "DIRECTOR":
        return RBACPolicyDecision(
            role="DIRECTOR",
            allowed_views=[
                "Five-Home Occupancy vs. 90% Floor",
                "14-Day Shift Coverage & Open Shifts",
                "VA Form 10-10EZ / 10-10SH 10-Day Clock Counts",
                "38 CFR § 51.41 Pending Alert Count (Aggregate)",
            ],
            blocked_views=[
                "Individual Resident Clinical Progress Notes / eMAR",
                "Individual Resident Family Billing Actions",
            ],
            can_view_clinical_notes=False,
            can_pause_family_bill=False,
            can_view_five_home_aggregates=True,
            banner_text="Director / Executive Role — De-identified Five-Home Operations View (individual clinical charts blocked).",
        )
    if role == "DON":
        return RBACPolicyDecision(
            role="DON",
            allowed_views=[
                "Resident Intake & Smudged Fax Verification",
                "Evening RN SBAR & 24h eMAR / Vitals Conflict Alerts",
                "30-Day Weight Watch & Bilingual Family Call Summaries",
                "11-Item Federal VA Survey Binder",
            ],
            blocked_views=[
                "Business Office Family Billing & Maintenance Charge Actions",
                "Individual Household Financial / Income Worksheets",
            ],
            can_view_clinical_notes=True,
            can_pause_family_bill=False,
            can_view_five_home_aggregates=True,
            banner_text="Director of Nursing (DON) Role — Clinical Safety & Survey Readiness View (financial billing controls blocked).",
        )
    return RBACPolicyDecision(
        role="BUSINESS_OFFICE",
        allowed_views=[
            "38 CFR § 51.41 VA 70%+ Rating Revenue & Billing Alert",
            "Pause Family Maintenance Charge & Queue Spanish Notice",
            "90% Occupancy & VA Form 10-10SH 10-Day Federal Per-Diem Trackers",
        ],
        blocked_views=[
            "Individual Clinical Progress Notes, SBAR & eMAR Medication Orders",
            "Resident Medical Diagnosis / Memory-Care Behavioral Notes",
        ],
        can_view_clinical_notes=False,
        can_pause_family_bill=True,
        can_view_five_home_aggregates=True,
        banner_text="Business Office Role — VA Per-Diem & Family Billing Protection View (clinical progress notes blocked by RBAC wall).",
    )
