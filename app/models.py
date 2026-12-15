"""Shared Pydantic domain models for the IDVA Five-Home Live Demo."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SYNTHETIC_DATA_LABEL = "Illustrative sample · 100% synthetic"
NEWEST_MODEL_BADGE = "Newest Gemini model · synthetic data"


class TelemetryRecord(BaseModel):
    """Structured call telemetry surfaced in the CIO Telemetry HUD (Shift+T)."""

    service: str
    model_or_api: str
    endpoint_region: str
    mode: Literal["LIVE", "REPLAY", "DETERMINISTIC"]
    latency_ms: float = 0.0
    status: Literal["OK", "BLOCKED", "ERROR", "AWAITING_CAPTURE"] = "OK"
    detail: str = ""
    token_usage: dict[str, Any] = Field(default_factory=dict)


class ResidentOverlayState(BaseModel):
    """Mutable per-run demo workflow state for Ray & Carmen Delgado."""

    resident_id: str = "res-ray-delgado-001"
    story_now: str = "2027-01-13T20:30:00-06:00"
    intake_med_confirmed: bool = False
    intake_confirmed_by: str = ""
    intake_confirmed_at: str = ""
    know_me_reviewer_approved: bool = False
    know_me_family_approved: bool = False
    know_me_card: dict[str, Any] = Field(default_factory=dict)
    sbar_signed: bool = False
    provider_notified_name: str = ""
    provider_notified_time: str = ""
    rn_assessment: str = ""
    rn_recommendation: str = ""
    sbar_transcript: str = ""
    sbar_conflict_acknowledged: bool = False
    family_call_logged: bool = False
    family_call_logged_at: str = ""
    family_call_summary_en: str = ""
    family_call_summary_es: str = ""
    carmen_bill_status: Literal["ACTIVE_NEEDS_PAUSE", "PAUSED_NOTICE_QUEUED"] = (
        "ACTIVE_NEEDS_PAUSE"
    )
    spanish_notice_queued: bool = False


class MedicationVerifyFlag(BaseModel):
    """Deterministic clinical safety check on an extracted hospital discharge order."""

    drug: str
    extracted_dose_text: str | None = None
    parsed_dose_mg: float | None = None
    ocr_confidence: float | None = None
    flagged: bool
    severity: Literal["CLEAR", "VERIFY_AGAINST_SCAN", "NOT_FOUND"]
    reasons: list[str] = Field(default_factory=list)
    recommended_action: str


class BedsideConflictResult(BaseModel):
    """Deterministic clinical cross-check of RN dictation against 24h eMAR + vitals."""

    story_now: str
    conflict_detected: bool
    conflict_banner: str = ""
    matched_emar_orders: list[dict[str, Any]] = Field(default_factory=list)
    matched_orthostatic_vitals: list[dict[str, Any]] = Field(default_factory=list)
    required_safety_phrases: list[str] = Field(default_factory=list)
    missing_from_draft: list[str] = Field(default_factory=list)
    span_coverage_passed: bool = True


class SBARDraft(BaseModel):
    """Structured SBAR draft produced by Enterprise Gemini (Pydantic response_schema)."""

    situation: str
    background: str
    assessment_prompt: str = Field(
        description="Prompt reminding the RN to enter their own clinical assessment (never fabricated)."
    )
    recommendation_prompt: str = Field(
        description="Prompt reminding the RN to enter their own recommendation & provider notification."
    )
    extracted_observations: list[str] = Field(default_factory=list)


class SBARSignRequest(BaseModel):
    """RN sign-off payload enforcing hard clinical safety gates."""

    rn_assessment: str
    rn_recommendation: str
    provider_notified_name: str
    provider_notified_time: str
    conflict_acknowledged: bool = False
    draft_text: str = ""
    transcript_text: str = ""


class WeightAlertResult(BaseModel):
    """Deterministic 30-day >=5.0% unintended weight-loss evaluation."""

    resident_id: str
    baseline_date: str
    baseline_weight_lb: float
    latest_date: str
    latest_weight_lb: float
    delta_lb: float
    pct_change: float
    window_days: int
    reweigh_confirmed: bool
    triggered: bool
    threshold_rule: str = "38 CFR § 51.160 / MDS 3.0 Section K (>= 5.0% loss in <= 30 days)"
    recommended_actions: list[str] = Field(default_factory=list)


class SurveyEvidenceItem(BaseModel):
    """Single item in Ray's 11-item federal VA survey binder."""

    id: str
    cfr: str
    title: str
    status: Literal["LOCATED", "PENDING"]
    source: str
    is_live_session_item: bool = False


class SurveyBinderResult(BaseModel):
    """Complete deterministic 11-item federal VA survey binder ledger."""

    resident_id: str
    resident_name: str
    total_items: int
    located_count: int
    pending_count: int
    items: list[SurveyEvidenceItem]
    status_headline: str
    cfr_note: str = (
        "Evidence located & organized for clinician/administrator review — never auto-certified."
    )


class HomeUnitMetric(BaseModel):
    """Governed per-home metric row with 90% floor and k >= 5 cell suppression."""

    home_id: str
    home_name: str
    region_label: str
    care_track: Literal["LTC", "DOMICILIARY"]
    recognized_capacity: int
    current_occupied: int
    occupancy_pct: float
    per_diem_floor_pct: float
    absence_rule_status: str
    hospital_absence_days_mtd: int
    veteran_mix_pct: float
    scheduled_shifts_14d: int
    required_shifts_14d: int
    open_shifts_14d: int
    shift_coverage_pct: float
    call_off_rate_suppressed: float | None = None
    cell_suppressed_k5: bool = False
    va_forms_pending_day10: int
    pending_5141_count: int
    data_label: str = SYNTHETIC_DATA_LABEL


RoleType = Literal["DIRECTOR", "DON", "BUSINESS_OFFICE"]


class RBACPolicyDecision(BaseModel):
    """Deterministic role-boundary access decision for Moment 06 Role Simulator."""

    role: RoleType
    allowed_views: list[str]
    blocked_views: list[str]
    can_view_clinical_notes: bool
    can_pause_family_bill: bool
    can_view_five_home_aggregates: bool
    banner_text: str
