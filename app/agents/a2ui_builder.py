"""Flat Adjacency-List A2UI v0.9 Surface Builder for Gemini Enterprise & Offline Mirror.

Strictly adheres to A2UI v0.9 specification:
  - Extension URI: https://a2ui.org/a2a-extension/a2ui/v0.9
  - Composite Catalog: https://www.gstatic.com/vertexaisearch/a2ui/v0_9/gemini_enterprise_composite_catalog.json
  - Standard Fallback Catalog: https://a2ui.org/specification/v0_9/standard_catalog.json
  - Every `updateComponents` uses a flat adjacency list with an explicit `"id": "root"` component
    and zero orphan/dangling component references.
"""

from __future__ import annotations

from typing import Any

from app.models import (
    NEWEST_MODEL_BADGE,
    SYNTHETIC_DATA_LABEL,
    HomeUnitMetric,
    RBACPolicyDecision,
    ResidentOverlayState,
    SurveyBinderResult,
    WeightAlertResult,
)

A2UI_V09_EXTENSION_URI = "https://a2ui.org/a2a-extension/a2ui/v0.9"
GE_COMPOSITE_CATALOG_ID = (
    "https://www.gstatic.com/vertexaisearch/a2ui/v0_9/gemini_enterprise_composite_catalog.json"
)
A2UI_STANDARD_CATALOG_ID = "https://a2ui.org/specification/v0_9/standard_catalog.json"


def resolve_catalog_mode(requested_mode: str, client_extensions: list[str] | None = None) -> str:
    """Resolve `composite_vega` vs `material_png` based on config and client capability header."""
    if requested_mode in ("composite_vega", "material_png"):
        return requested_mode
    if client_extensions:
        joined = " ".join(client_extensions).lower()
        if "material_png" in joined or "standard_catalog" in joined:
            return "material_png"
    return "composite_vega"


def build_agent_card(
    name: str,
    description: str,
    url: str,
    skills: list[dict[str, Any]],
    starter_prompts: list[str],
) -> dict[str, Any]:
    """Construct an A2A Agent Card declaring A2UI v0.9 + Gemini Enterprise composite catalog."""
    return {
        "name": name,
        "description": description,
        "url": url,
        "version": "1.0.0",
        "protocolVersion": "0.3.0",
        "defaultInputModes": ["text", "text/plain"],
        "defaultOutputModes": ["text", "text/plain", "application/json+a2ui"],
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
            "extensions": [
                {
                    "uri": A2UI_V09_EXTENSION_URI,
                    "description": "Renders interactive BI dashboards, charts, and clinical review cards via A2UI v0.9",
                    "required": False,
                    "params": {
                        "supportedCatalogIds": [
                            GE_COMPOSITE_CATALOG_ID,
                            A2UI_STANDARD_CATALOG_ID,
                        ],
                        "acceptsInlineCatalogs": False,
                    },
                }
            ],
        },
        "skills": skills,
        "starterPrompts": starter_prompts,
        "metadata": {
            "data_classification": SYNTHETIC_DATA_LABEL,
            "compliance_note": "100% synthetic demonstration data; zero real PHI/PII.",
        },
    }


def _chart_component(
    comp_id: str,
    title: str,
    vegalite_spec: dict[str, Any],
    chart_mode: str,
    png_url: str | None = None,
    inline_svg: str | None = None,
) -> dict[str, Any]:
    if chart_mode == "material_png" and png_url:
        return {
            "id": comp_id,
            "component": "Image",
            "url": png_url,
            "altText": title,
            "fit": "contain",
            "offlineSvg": inline_svg or "",
        }
    return {
        "id": comp_id,
        "component": "VegaChart",
        "title": title,
        "spec": vegalite_spec,
        "fallbackPngUrl": png_url or "",
        "offlineSvg": inline_svg or "",
    }


def build_executive_dashboard_surface(
    surface_id: str,
    metrics: list[HomeUnitMetric],
    benefit_alert: dict[str, Any],
    rbac: RBACPolicyDecision,
    selected_home: str,
    occupancy_spec: dict[str, Any],
    staffing_spec: dict[str, Any],
    chart_mode: str = "composite_vega",
    occupancy_png_url: str | None = None,
    staffing_png_url: str | None = None,
    occupancy_svg: str | None = None,
    staffing_svg: str | None = None,
) -> list[dict[str, Any]]:
    """Build Moment 06 Five-Home Executive BI Dashboard A2UI v0.9 message sequence."""
    catalog_id = GE_COMPOSITE_CATALOG_ID if chart_mode == "composite_vega" else A2UI_STANDARD_CATALOG_ID

    total_occ = sum(m.current_occupied for m in metrics)
    total_cap = sum(m.recognized_capacity for m in metrics)
    overall_occ_pct = round((total_occ / total_cap) * 100.0, 1) if total_cap else 0.0
    total_open_shifts = sum(m.open_shifts_14d for m in metrics)
    total_va_forms = sum(m.va_forms_pending_day10 for m in metrics)
    total_5141 = sum(m.pending_5141_count for m in metrics)

    bill_paused = benefit_alert.get("billing_status") == "PAUSED_NOTICE_QUEUED"

    components: list[dict[str, Any]] = [
        {
            "id": "root",
            "component": "Canvas",
            "title": "Illinois Veterans' Homes — Five-Home Executive Command",
            "autoOpen": True,
            "child": "main_col",
        },
        {
            "id": "main_col",
            "component": "Column",
            "gap": "medium",
            "children": [
                "banner_row",
                "controls_row",
                "kpi_grid",
                "charts_row",
                "alert_card",
                "rbac_card",
            ],
        },
        {
            "id": "banner_row",
            "component": "Row",
            "gap": "small",
            "children": ["synthetic_badge", "role_banner"],
        },
        {
            "id": "synthetic_badge",
            "component": "Badge",
            "text": SYNTHETIC_DATA_LABEL,
            "tone": "info",
        },
        {
            "id": "role_banner",
            "component": "Text",
            "text": rbac.banner_text,
            "variant": "caption",
        },
        {
            "id": "controls_row",
            "component": "Row",
            "gap": "medium",
            "children": ["role_toggle", "home_select"],
        },
        {
            "id": "role_toggle",
            "component": "MaterialButtonToggle",
            "label": "Role Boundary Simulator",
            "value": rbac.role,
            "options": [
                {"value": "DIRECTOR", "label": "Director"},
                {"value": "DON", "label": "DON (Clinical)"},
                {"value": "BUSINESS_OFFICE", "label": "Business Office"},
            ],
            "action": {"event": {"name": "switch_role", "context": {"role": {"path": "/selectedRole"}}}},
        },
        {
            "id": "home_select",
            "component": "MaterialSelect",
            "label": "Filter Home",
            "value": selected_home,
            "options": [
                {"value": "all", "label": "All 5 Homes (LaSalle, Quincy, Manteno, Anna, Chicago)"},
                {"value": "lasalle", "label": "LaSalle (Host)"},
                {"value": "quincy", "label": "Quincy (LTC 210 + Domiciliary 88)"},
                {"value": "manteno", "label": "Manteno"},
                {"value": "anna", "label": "Anna (k>=5 Privacy Active)"},
                {"value": "chicago", "label": "Chicago"},
            ],
            "action": {"event": {"name": "filter_home", "context": {"home": {"path": "/selectedHome"}}}},
        },
        {
            "id": "kpi_grid",
            "component": "Row",
            "gap": "medium",
            "children": ["kpi_census", "kpi_floor", "kpi_shifts", "kpi_5141"],
        },
        {
            "id": "kpi_census",
            "component": "Card",
            "title": "Recognized Census",
            "child": "kpi_census_val",
        },
        {
            "id": "kpi_census_val",
            "component": "Text",
            "text": f"{total_occ} / {total_cap} beds ({overall_occ_pct}%)",
            "variant": "h3",
        },
        {
            "id": "kpi_floor",
            "component": "Card",
            "title": "VA 10-Day Forms",
            "child": "kpi_floor_val",
        },
        {
            "id": "kpi_floor_val",
            "component": "Text",
            "text": f"{total_va_forms} pending (LaSalle Day 3/10)",
            "variant": "h3",
        },
        {
            "id": "kpi_shifts",
            "component": "Card",
            "title": "14-Day Open Shifts",
            "child": "kpi_shifts_val",
        },
        {
            "id": "kpi_shifts_val",
            "component": "Text",
            "text": f"{total_open_shifts} open shifts across scope",
            "variant": "h3",
        },
        {
            "id": "kpi_5141",
            "component": "Card",
            "title": "38 CFR § 51.41 Alerts",
            "child": "kpi_5141_val",
        },
        {
            "id": "kpi_5141_val",
            "component": "Text",
            "text": "0 pending (Bill paused!)" if total_5141 == 0 else f"{total_5141} urgent billing pause",
            "variant": "h3",
        },
        {
            "id": "charts_row",
            "component": "Row",
            "gap": "medium",
            "children": ["occupancy_chart", "staffing_chart"],
        },
        _chart_component(
            "occupancy_chart",
            "Five-Home Occupancy vs. 90% Federal Per-Diem Floor",
            occupancy_spec,
            chart_mode,
            png_url=occupancy_png_url,
            inline_svg=occupancy_svg,
        ),
        _chart_component(
            "staffing_chart",
            "14-Day Nursing & Aide Shift Coverage",
            staffing_spec,
            chart_mode,
            png_url=staffing_png_url,
            inline_svg=staffing_svg,
        ),
        {
            "id": "alert_card",
            "component": "Card",
            "title": "38 CFR § 51.41 Family Billing Protection Alert — LaSalle",
            "child": "alert_col",
        },
        {
            "id": "alert_col",
            "component": "Column",
            "gap": "small",
            "children": ["alert_summary", "alert_action_btn"],
        },
        {
            "id": "alert_summary",
            "component": "Text",
            "text": (
                f"{benefit_alert['resident_display_name']} VA rating updated "
                f"{benefit_alert['prior_va_rating_pct']}% → {benefit_alert['new_va_rating_pct']}%+ "
                f"(effective {benefit_alert['award_effective_date']}). "
                f"Monthly family charge: ${benefit_alert['monthly_family_charge_usd']:,.2f}/mo. "
                + (
                    "STATUS: BILL PAUSED · Spanish notice queued for Business Office sign-off."
                    if bill_paused
                    else "ACTION NEEDED: Pause Carmen Delgado's maintenance charge & reconcile federal per diem."
                )
            ),
            "variant": "body",
        },
        {
            "id": "alert_action_btn",
            "component": "Button",
            "label": (
                "Carmen's Bill Paused · Spanish Notice Queued"
                if bill_paused
                else (
                    "Pause Carmen's Bill · Queue Spanish Notice for Review"
                    if rbac.can_pause_family_bill
                    else "Switch to Business Office Role to Pause Family Bill"
                )
            ),
            "variant": "secondary" if bill_paused else "primary",
            "disabled": bill_paused,
            "action": {
                "event": {
                    "name": "pause_carmen_bill" if rbac.can_pause_family_bill else "switch_role",
                    "context": (
                        {"alert_id": benefit_alert["alert_id"], "role": rbac.role}
                        if rbac.can_pause_family_bill
                        else {"role": "BUSINESS_OFFICE"}
                    ),
                }
            },
        },
        {
            "id": "rbac_card",
            "component": "Card",
            "title": f"Active Role-Boundary Wall ({rbac.role})",
            "child": "rbac_text",
        },
        {
            "id": "rbac_text",
            "component": "Text",
            "text": (
                f"Allowed: {', '.join(rbac.allowed_views)}  |  "
                f"Blocked by RBAC: {', '.join(rbac.blocked_views)}"
            ),
            "variant": "caption",
        },
    ]

    return [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": surface_id,
                "catalogId": catalog_id,
                "theme": {
                    "primaryColor": "#1A73E8",
                    "font": "Google Sans, Inter, sans-serif",
                },
            },
        },
        {
            "version": "v0.9",
            "updateComponents": {
                "surfaceId": surface_id,
                "components": components,
            },
        },
        {
            "version": "v0.9",
            "updateDataModel": {
                "surfaceId": surface_id,
                "path": "/",
                "value": {
                    "selectedRole": rbac.role,
                    "selectedHome": selected_home,
                    "overallOccupancyPct": overall_occ_pct,
                    "totalOpenShifts": total_open_shifts,
                    "carmenBillPaused": bill_paused,
                    "homes": [m.model_dump() for m in metrics],
                    "benefitAlert": benefit_alert,
                },
            },
        },
    ]


def build_intake_workbench_surface(
    surface_id: str,
    overlay: ResidentOverlayState,
    carvedilol_flag: dict[str, Any] | None,
    decisions_payload: dict[str, Any] | None,
    crop_image_url: str,
    polst_image_url: str,
    chart_mode: str = "composite_vega",
    intake_capture_status: str = "OK",
) -> list[dict[str, Any]]:
    """Build Moment 02 Intake Workbench + Know Me Card A2UI v0.9 surface (with Newest Model badge)."""
    catalog_id = GE_COMPOSITE_CATALOG_ID if chart_mode == "composite_vega" else A2UI_STANDARD_CATALOG_ID
    km = overlay.know_me_card
    med_done = overlay.intake_med_confirmed

    if decisions_payload and decisions_payload.get("scores"):
        scores_text = " · ".join(
            f"{k}: P={v:.2f}" for k, v in decisions_payload["scores"].items()
        )
        tok = decisions_payload.get("total_output_tokens")
        decisions_line = f"Gemini Decisions ({decisions_payload.get('model', 'gemini-decision-1')}): {scores_text} (output_tokens={tok})"
    else:
        decisions_line = (
            "AWAITING LIVE CAPTURE — Run `DEMO_MODE=LIVE uv run python scripts/capture_live_golden.py` "
            "to record authentic Document AI OCR, Cloud DLP redaction, and Gemini Decisions scores."
        )

    if med_done:
        med_flag_summary = (
            "CONFIRMED by Nurse: Carvedilol 12.5 mg PO BID verified against original fax scan."
        )
    elif carvedilol_flag is None or intake_capture_status == "AWAITING_LIVE_CAPTURE":
        med_flag_summary = (
            "AWAITING LIVE OCR CAPTURE — Inspect the original cropped fax scan image above. "
            "No Document AI OCR confidence or Decisions score is fabricated offline before golden capture."
        )
    else:
        med_flag_summary = (
            f"HOLD FOR RN/PHARMACIST CHECK: OCR read '{carvedilol_flag.get('extracted_dose_text')}' "
            f"(conf={carvedilol_flag.get('ocr_confidence')}). "
            f"Reasons: {'; '.join(carvedilol_flag.get('reasons', []))}"
        )

    components: list[dict[str, Any]] = [
        {
            "id": "root",
            "component": "Canvas",
            "title": "Ray Delgado — Admission Intake Workbench & 'Know Me' Card",
            "autoOpen": True,
            "child": "intake_col",
        },
        {
            "id": "intake_col",
            "component": "Column",
            "gap": "medium",
            "children": [
                "badges_row",
                "med_verify_card",
                "polst_card",
                "know_me_card",
            ],
        },
        {
            "id": "badges_row",
            "component": "Row",
            "gap": "small",
            "children": ["synthetic_pill", "newest_model_pill", "dlp_pill"],
        },
        {
            "id": "synthetic_pill",
            "component": "Badge",
            "text": SYNTHETIC_DATA_LABEL,
            "tone": "info",
        },
        {
            "id": "newest_model_pill",
            "component": "Badge",
            "text": NEWEST_MODEL_BADGE,
            "tone": "accent",
        },
        {
            "id": "dlp_pill",
            "component": "Badge",
            "text": "Cloud DLP Redacted SSN (900-00-1234) Before AI",
            "tone": "success",
        },
        {
            "id": "med_verify_card",
            "component": "Card",
            "title": "Page 2 Medication Reconciliation — Smudged Decimal Flagged",
            "child": "med_verify_col",
        },
        {
            "id": "med_verify_col",
            "component": "Column",
            "gap": "small",
            "children": [
                "crop_image",
                "med_flag_text",
                "decisions_advisory_text",
                "confirm_med_btn",
            ],
        },
        {
            "id": "crop_image",
            "component": "Image",
            "url": crop_image_url,
            "altText": "Cropped Page 2 fax scan showing smudged Carvedilol 12.5 mg PO decimal",
            "fit": "contain",
        },
        {
            "id": "med_flag_text",
            "component": "Text",
            "text": med_flag_summary,
            "variant": "body",
        },
        {
            "id": "decisions_advisory_text",
            "component": "Text",
            "text": decisions_line,
            "variant": "caption",
        },
        {
            "id": "confirm_med_btn",
            "component": "Button",
            "label": (
                "Carvedilol 12.5 mg PO BID Confirmed"
                if med_done
                else "Confirm Carvedilol 12.5 mg PO BID Against Scan"
            ),
            "variant": "secondary" if med_done else "primary",
            "disabled": med_done,
            "action": {
                "event": {
                    "name": "confirm_carvedilol_dose",
                    "context": {"drug": "Carvedilol", "confirmed_dose": "12.5 mg PO BID"},
                }
            },
        },
        {
            "id": "polst_card",
            "component": "Card",
            "title": "Page 3 IDPH POLST — Unaltered Original Scan Only (Zero AI Transcription)",
            "child": "polst_col",
        },
        {
            "id": "polst_col",
            "component": "Column",
            "gap": "small",
            "children": ["polst_note", "polst_image"],
        },
        {
            "id": "polst_note",
            "component": "Text",
            "text": "Strict clinical safety boundary: Page 3 was isolated BEFORE OCR and NEVER sent to Document AI or Gemini. Clinician verifies checkboxes directly on original scan.",
            "variant": "caption",
        },
        {
            "id": "polst_image",
            "component": "Image",
            "url": polst_image_url,
            "altText": "Unaltered synthetic IDPH POLST original scan",
            "fit": "contain",
        },
        {
            "id": "know_me_card",
            "component": "Card",
            "title": "Ray's 'Know Me' Dignity Card (From Carmen's Spanish Story)",
            "child": "know_me_col",
        },
        {
            "id": "know_me_col",
            "component": "Column",
            "gap": "small",
            "children": ["know_me_details", "know_me_actions_row"],
        },
        {
            "id": "know_me_details",
            "component": "Text",
            "text": (
                f"Goes by: {km.get('goes_by', 'Ray')}  ·  Service: {km.get('service_honor', 'U.S. Army, Vietnam')}\n"
                f"Hearing: {km.get('hearing_cue', '')}\n"
                f"Comfort: {km.get('comfort_cue', '')}\n"
                f"Favorites: {km.get('favorites', '')}  ·  Language: {km.get('language_cue', '')}"
            ),
            "variant": "body",
        },
        {
            "id": "know_me_actions_row",
            "component": "Row",
            "gap": "small",
            "children": ["approve_reviewer_btn", "approve_family_btn"],
        },
        {
            "id": "approve_reviewer_btn",
            "component": "Button",
            "label": (
                "Bilingual Reviewer Approved"
                if overlay.know_me_reviewer_approved
                else "Mark Bilingual Reviewer Approved"
            ),
            "variant": "secondary" if overlay.know_me_reviewer_approved else "primary",
            "disabled": overlay.know_me_reviewer_approved,
            "action": {"event": {"name": "approve_know_me_reviewer", "context": {}}},
        },
        {
            "id": "approve_family_btn",
            "component": "Button",
            "label": (
                "Carmen (Family) Approved"
                if overlay.know_me_family_approved
                else "Mark Family (Carmen) Approved"
            ),
            "variant": "secondary" if overlay.know_me_family_approved else "primary",
            "disabled": overlay.know_me_family_approved,
            "action": {"event": {"name": "approve_know_me_family", "context": {}}},
        },
    ]

    return [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": surface_id,
                "catalogId": catalog_id,
                "theme": {"primaryColor": "#1A73E8", "font": "Google Sans, Inter, sans-serif"},
            },
        },
        {
            "version": "v0.9",
            "updateComponents": {"surfaceId": surface_id, "components": components},
        },
        {
            "version": "v0.9",
            "updateDataModel": {
                "surfaceId": surface_id,
                "path": "/",
                "value": {
                    "intakeMedConfirmed": med_done,
                    "knowMeReviewerApproved": overlay.know_me_reviewer_approved,
                    "knowMeFamilyApproved": overlay.know_me_family_approved,
                    "carvedilolFlag": carvedilol_flag,
                    "knowMeCard": km,
                },
            },
        },
    ]


def build_weight_watch_surface(
    surface_id: str,
    overlay: ResidentOverlayState,
    weight_alert: WeightAlertResult,
    weight_spec: dict[str, Any],
    chart_mode: str = "composite_vega",
    weight_png_url: str | None = None,
    weight_svg: str | None = None,
) -> list[dict[str, Any]]:
    """Build Moment 04 Weight Watch & Bilingual Family Call A2UI v0.9 surface."""
    catalog_id = GE_COMPOSITE_CATALOG_ID if chart_mode == "composite_vega" else A2UI_STANDARD_CATALOG_ID
    components: list[dict[str, Any]] = [
        {
            "id": "root",
            "component": "Canvas",
            "title": "Ray Delgado — 28-Day Weight Watch & Warm Family Outreach",
            "autoOpen": True,
            "child": "wt_col",
        },
        {
            "id": "wt_col",
            "component": "Column",
            "gap": "medium",
            "children": [
                "wt_badges",
                "wt_chart",
                "wt_actions_card",
                "wt_call_card",
            ],
        },
        {
            "id": "wt_badges",
            "component": "Row",
            "gap": "small",
            "children": ["wt_synth_badge", "wt_rule_badge"],
        },
        {
            "id": "wt_synth_badge",
            "component": "Badge",
            "text": SYNTHETIC_DATA_LABEL,
            "tone": "info",
        },
        {
            "id": "wt_rule_badge",
            "component": "Badge",
            "text": (
                f"38 CFR § 51.160 TRIGGERED ({weight_alert.pct_change:+.1f}% · Re-weigh Confirmed)"
                if weight_alert.triggered
                else "Within 30-day weight band"
            ),
            "tone": "warning" if weight_alert.triggered else "success",
        },
        _chart_component(
            "wt_chart",
            f"Ray Delgado 28-Day Weight Trend ({weight_alert.pct_change:+.1f}%)",
            weight_spec,
            chart_mode,
            png_url=weight_png_url,
            inline_svg=weight_svg,
        ),
        {
            "id": "wt_actions_card",
            "component": "Card",
            "title": "Recommended Early-Intervention Steps",
            "child": "wt_actions_text",
        },
        {
            "id": "wt_actions_text",
            "component": "Text",
            "text": "\n".join(f"• {a}" for a in weight_alert.recommended_actions),
            "variant": "body",
        },
        {
            "id": "wt_call_card",
            "component": "Card",
            "title": "Bilingual Family Wellness Call — Carmen Delgado (Español ↔ English)",
            "child": "wt_call_col",
        },
        {
            "id": "wt_call_col",
            "component": "Column",
            "gap": "small",
            "children": ["wt_call_status", "wt_log_call_btn"],
        },
        {
            "id": "wt_call_status",
            "component": "Text",
            "text": (
                f"CALL LOGGED ({overlay.family_call_logged_at}): {overlay.family_call_summary_en or 'Warm bilingual wellness call completed; Carmen shared Ray loves warm chicken soup and black coffee and will visit tomorrow afternoon.'}"
                if overlay.family_call_logged
                else "Use Tab B (Live Translate with pinned preset voices — zero voiceprints) to place the warm wellness call, then log the bilingual family note here. Qualified medical interpreters remain mandatory for clinical consent."
            ),
            "variant": "body",
        },
        {
            "id": "wt_log_call_btn",
            "component": "Button",
            "label": (
                "Family Call Logged to Care Record"
                if overlay.family_call_logged
                else "Log Approved Bilingual Family Call Summary"
            ),
            "variant": "secondary" if overlay.family_call_logged else "primary",
            "disabled": overlay.family_call_logged,
            "action": {"event": {"name": "log_family_call", "context": {}}},
        },
    ]

    return [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": surface_id,
                "catalogId": catalog_id,
                "theme": {"primaryColor": "#1A73E8", "font": "Google Sans, Inter, sans-serif"},
            },
        },
        {
            "version": "v0.9",
            "updateComponents": {"surfaceId": surface_id, "components": components},
        },
        {
            "version": "v0.9",
            "updateDataModel": {
                "surfaceId": surface_id,
                "path": "/",
                "value": {
                    "weightAlert": weight_alert.model_dump(),
                    "familyCallLogged": overlay.family_call_logged,
                },
            },
        },
    ]


def build_survey_binder_surface(
    surface_id: str,
    binder: SurveyBinderResult,
    decisions_payload: dict[str, Any] | None = None,
    policy_comparison: dict[str, Any] | None = None,
    chart_mode: str = "composite_vega",
) -> list[dict[str, Any]]:
    """Build Moment 05 11-Item Federal VA Survey Binder A2UI v0.9 surface (with Newest Model badge)."""
    catalog_id = GE_COMPOSITE_CATALOG_ID if chart_mode == "composite_vega" else A2UI_STANDARD_CATALOG_ID

    located_lines = [
        f"[LOCATED] {it.cfr} — {it.title} ({it.source})"
        for it in binder.items
        if it.status == "LOCATED"
    ]
    pending_lines = [
        f"[PENDING] {it.cfr} — {it.title} ({it.source})"
        for it in binder.items
        if it.status == "PENDING"
    ]

    if decisions_payload and decisions_payload.get("scores"):
        scores_str = " · ".join(f"{k}: P={v:.2f}" for k, v in decisions_payload["scores"].items())
        decisions_text = f"Gemini Decisions ({decisions_payload.get('model', 'gemini-decision-1')}): {scores_str} (output_tokens={decisions_payload.get('total_output_tokens')})"
    else:
        decisions_text = (
            "Deterministic 11-item evidence ledger active (Gemini Decisions advisory cross-check runs in LIVE mode)."
        )

    children = [
        "sb_badges",
        "sb_headline",
        "sb_located_card",
        "sb_pending_card",
        "sb_decisions_card",
        "sb_compare_btn",
    ]
    components: list[dict[str, Any]] = [
        {
            "id": "root",
            "component": "Canvas",
            "title": f"Federal VA Survey Binder — {binder.resident_name}",
            "autoOpen": True,
            "child": "sb_col",
        },
        {
            "id": "sb_col",
            "component": "Column",
            "gap": "medium",
            "children": children,
        },
        {
            "id": "sb_badges",
            "component": "Row",
            "gap": "small",
            "children": ["sb_synth_badge", "sb_newest_badge", "sb_count_badge"],
        },
        {
            "id": "sb_synth_badge",
            "component": "Badge",
            "text": SYNTHETIC_DATA_LABEL,
            "tone": "info",
        },
        {
            "id": "sb_newest_badge",
            "component": "Badge",
            "text": NEWEST_MODEL_BADGE,
            "tone": "accent",
        },
        {
            "id": "sb_count_badge",
            "component": "Badge",
            "text": binder.status_headline,
            "tone": "success" if binder.located_count >= 9 else "warning",
        },
        {
            "id": "sb_headline",
            "component": "Text",
            "text": binder.cfr_note,
            "variant": "caption",
        },
        {
            "id": "sb_located_card",
            "component": "Card",
            "title": f"Located Evidence ({binder.located_count} of {binder.total_items})",
            "child": "sb_located_text",
        },
        {
            "id": "sb_located_text",
            "component": "Text",
            "text": "\n".join(located_lines),
            "variant": "body",
        },
        {
            "id": "sb_pending_card",
            "component": "Card",
            "title": f"Still Pending Clinician / IDT Sign-Off ({binder.pending_count} of {binder.total_items})",
            "child": "sb_pending_text",
        },
        {
            "id": "sb_pending_text",
            "component": "Text",
            "text": "\n".join(pending_lines) if pending_lines else "No pending items.",
            "variant": "body",
        },
        {
            "id": "sb_decisions_card",
            "component": "Card",
            "title": "Advisory Completeness Cross-Check (Gemini Decisions API)",
            "child": "sb_decisions_text",
        },
        {
            "id": "sb_decisions_text",
            "component": "Text",
            "text": decisions_text,
            "variant": "caption",
        },
        {
            "id": "sb_compare_btn",
            "component": "Button",
            "label": "Compare LaSalle vs. Manteno Memory-Care SOP (Zero-PHI)",
            "variant": "secondary",
            "action": {"event": {"name": "compare_lasalle_manteno_sops", "context": {}}},
        },
    ]

    if policy_comparison:
        children.append("sb_policy_card")
        components.extend(
            [
                {
                    "id": "sb_policy_card",
                    "component": "Card",
                    "title": "Zero-PHI SOP Comparison — LaSalle vs. Manteno (Memory-Care De-Escalation)",
                    "child": "sb_policy_text",
                },
                {
                    "id": "sb_policy_text",
                    "component": "Text",
                    "text": (
                        f"LaSalle ({policy_comparison['lasalle_sop']['document_id']}): "
                        f"{policy_comparison['lasalle_sop']['excerpt']}\n\n"
                        f"Manteno ({policy_comparison['manteno_sop']['document_id']}): "
                        f"{policy_comparison['manteno_sop']['excerpt']}\n\n"
                        f"Key Delta: LaSalle explicitly integrates the 'Know Me' dignity card, orthostatic/pain rule-out, "
                        f"and 24-hour family outreach before any PRN behavioral medication."
                    ),
                    "variant": "body",
                },
            ]
        )

    return [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": surface_id,
                "catalogId": catalog_id,
                "theme": {"primaryColor": "#1A73E8", "font": "Google Sans, Inter, sans-serif"},
            },
        },
        {
            "version": "v0.9",
            "updateComponents": {"surfaceId": surface_id, "components": components},
        },
        {
            "version": "v0.9",
            "updateDataModel": {
                "surfaceId": surface_id,
                "path": "/",
                "value": {
                    "binder": binder.model_dump(),
                },
            },
        },
    ]
