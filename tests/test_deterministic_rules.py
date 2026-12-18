"""Deterministic clinical, fiscal, privacy, and RBAC rules test suite."""

from __future__ import annotations

import pytest

from app.models import ResidentOverlayState, SBARSignRequest
from app.services.idva_home_rules import (
    HOME_PROFILES,
    STATEWIDE_IDVA_RULES,
    evaluate_infectious_disease_notice,
    evaluate_intake_rules,
)
from app.services.rules_engine import (
    build_survey_binder,
    compute_home_metrics,
    evaluate_bedside_conflict,
    evaluate_medication_ocr,
    evaluate_rbac_policy,
    evaluate_weight_loss_30d,
    validate_sbar_signoff,
)
from app.services.store_service import load_seed_data


def test_carvedilol_smudge_flags_low_confidence_and_missing_decimal() -> None:
    flag_split = evaluate_medication_ocr("Carvedilol", "12 5 mg PO", 0.72)
    assert flag_split.flagged is True
    assert flag_split.severity == "VERIFY_AGAINST_SCAN"
    assert len(flag_split.reasons) >= 2

    flag_125 = evaluate_medication_ocr("Carvedilol", "125 mg PO", 0.94)
    assert flag_125.flagged is True
    assert flag_125.parsed_dose_mg == 125.0
    assert any("formulary ceiling" in r for r in flag_125.reasons)

    flag_clean = evaluate_medication_ocr("Carvedilol", "12.5 mg PO", 0.98)
    assert flag_clean.flagged is False
    assert flag_clean.severity == "CLEAR"

    flag_missing = evaluate_medication_ocr("Carvedilol", None, None)
    assert flag_missing.flagged is True
    assert flag_missing.severity == "NOT_FOUND"
    assert flag_missing.ocr_confidence is None

    flag_no_conf = evaluate_medication_ocr("Carvedilol", "12.5 mg PO", None)
    assert flag_no_conf.flagged is True
    assert flag_no_conf.ocr_confidence is None


@pytest.mark.parametrize(
    "story_now",
    [
        "2026-12-06T20:30:00-06:00",
        "2027-01-13T20:30:00-06:00",
        "2027-06-01T20:30:00-05:00",
    ],
)
def test_bedside_conflict_and_weight_rules_invariant_across_story_clock(story_now: str) -> None:
    seed = load_seed_data()
    resident = seed["resident"]

    transcript = (
        "Ray Delgado, room 214, evening check. Resting quietly after dinner, drank half his fluids, "
        "no new medication changes tonight, did appear slightly unsteady walking to the restroom."
    )
    draft_preserving = f"Situation: {transcript} Background: 17:45 Tamsulosin 0.4 mg PO; 19:30 BP 136/82 to 102/64."

    res = evaluate_bedside_conflict(
        transcript_text=transcript,
        draft_text=draft_preserving,
        emar_24h=resident["emar_24h"],
        vitals_24h=resident["vitals_24h"],
        story_now=story_now,
    )
    assert res.conflict_detected is True
    assert len(res.matched_emar_orders) == 1
    assert res.matched_emar_orders[0]["drug"] == "Tamsulosin"
    assert len(res.matched_orthostatic_vitals) == 1
    assert res.matched_orthostatic_vitals[0]["systolic_drop_mmhg"] == 34
    assert res.span_coverage_passed is True

    # Weight rule must evaluate identically regardless of calendar date via explicit story_now
    wt = evaluate_weight_loss_30d(resident["weight_history_offsets_days"], story_now)
    assert wt.triggered is True
    assert wt.pct_change == -5.3
    assert wt.delta_lb == -9.0
    assert wt.reweigh_confirmed is True


def test_span_coverage_omission_guard_blocks_dropped_safety_phrase() -> None:
    seed = load_seed_data()
    resident = seed["resident"]
    transcript = "No new medication changes tonight, did appear slightly unsteady walking to the restroom."
    omitted_draft = "Ray Delgado resting quietly after dinner and drank half his fluids."

    conflict = evaluate_bedside_conflict(
        transcript_text=transcript,
        draft_text=omitted_draft,
        emar_24h=resident["emar_24h"],
        vitals_24h=resident["vitals_24h"],
        story_now="2027-01-13T20:30:00-06:00",
    )
    assert conflict.span_coverage_passed is False
    assert "slightly unsteady walking to the restroom" in conflict.missing_from_draft

    req = SBARSignRequest(
        rn_assessment="High fall risk secondary to orthostatic hypotension post-Tamsulosin.",
        rn_recommendation="Bed alarm on, assisted ambulation, on-call MD notified.",
        provider_notified_name="Dr. M. Patel",
        provider_notified_time="20:36 CST",
        conflict_acknowledged=True,
        draft_text=omitted_draft,
        transcript_text=transcript,
    )
    ok, errors = validate_sbar_signoff(req, conflict)
    assert ok is False
    assert any("Omission guard" in e for e in errors)


def test_sbar_signoff_rejects_blank_assessment_provider_or_unacknowledged_conflict() -> None:
    seed = load_seed_data()
    resident = seed["resident"]
    transcript = "No new medication changes tonight, slightly unsteady walking to the restroom."
    draft = f"Situation: {transcript}"
    conflict = evaluate_bedside_conflict(
        transcript_text=transcript,
        draft_text=draft,
        emar_24h=resident["emar_24h"],
        vitals_24h=resident["vitals_24h"],
        story_now="2027-01-13T20:30:00-06:00",
    )

    bad_req = SBARSignRequest(
        rn_assessment="",
        rn_recommendation="",
        provider_notified_name="",
        provider_notified_time="",
        conflict_acknowledged=False,
        draft_text=draft,
        transcript_text=transcript,
    )
    ok, errors = validate_sbar_signoff(bad_req, conflict)
    assert ok is False
    assert len(errors) == 5

    good_req = SBARSignRequest(
        rn_assessment="Orthostatic fall risk post-Tamsulosin initiation; gait unsteady.",
        rn_recommendation="Hold next Tamsulosin pending MD review; assisted toileting & q2h orthostatics.",
        provider_notified_name="Dr. M. Patel",
        provider_notified_time="20:36 CST",
        conflict_acknowledged=True,
        draft_text=draft,
        transcript_text=transcript,
    )
    ok2, errors2 = validate_sbar_signoff(good_req, conflict)
    assert ok2 is True
    assert errors2 == []


def test_weight_loss_rule_requires_confirmed_reweigh() -> None:
    unconfirmed_rows = [
        {"days_ago": 28, "weight_lb": 170.0, "reweigh_confirmed": True},
        {"days_ago": 0, "weight_lb": 160.5, "reweigh_confirmed": False},
    ]
    res = evaluate_weight_loss_30d(unconfirmed_rows, "2027-01-13T20:30:00-06:00")
    assert res.pct_change <= -5.0
    assert res.reweigh_confirmed is False
    assert res.triggered is False


def test_survey_binder_advances_deterministically_from_6_to_9_never_auto_certified() -> None:
    seed = load_seed_data()
    resident = seed["resident"]

    start = build_survey_binder(resident, ResidentOverlayState())
    assert start.total_items == 11
    assert start.located_count == 6
    assert start.pending_count == 5

    after_story = build_survey_binder(
        resident,
        ResidentOverlayState(
            intake_med_confirmed=True,
            sbar_signed=True,
            family_call_logged=True,
        ),
    )
    assert after_story.located_count == 9
    assert after_story.pending_count == 2
    assert "9 of 11" in after_story.status_headline
    pending_titles = [it.title.lower() for it in after_story.items if it.status == "PENDING"]
    assert any("comprehensive care plan pending signature" in t for t in pending_titles)
    assert "auto-certified" in after_story.cfr_note.lower()


def test_five_home_metrics_quincy_split_and_anna_k5_suppression() -> None:
    seed = load_seed_data()
    metrics = compute_home_metrics(seed["home_units"])
    by_id = {m.home_id: m for m in metrics}

    assert by_id["quincy_ltc"].recognized_capacity == 210
    assert by_id["quincy_ltc"].care_track == "LTC"
    assert by_id["quincy_dom"].recognized_capacity == 88
    assert by_id["quincy_dom"].care_track == "DOMICILIARY"
    assert by_id["quincy_dom"].absence_rule_status == "DOMICILIARY_96HR_RULE"

    assert by_id["anna"].cell_suppressed_k5 is True
    assert by_id["anna"].call_off_rate_suppressed is None
    assert by_id["lasalle"].cell_suppressed_k5 is False
    assert by_id["lasalle"].call_off_rate_suppressed == 4.2


def test_rbac_role_boundaries() -> None:
    director = evaluate_rbac_policy("DIRECTOR")
    don = evaluate_rbac_policy("DON")
    biz = evaluate_rbac_policy("BUSINESS_OFFICE")

    assert director.can_view_clinical_notes is False
    assert director.can_pause_family_bill is False
    assert don.can_view_clinical_notes is True
    assert don.can_pause_family_bill is False
    assert biz.can_view_clinical_notes is False
    assert biz.can_pause_family_bill is True


def test_idva_per_home_and_overall_intake_rules_matrix() -> None:
    # 1. All 5 homes present with verified official profiles
    assert set(HOME_PROFILES.keys()) == {"anna", "chicago", "lasalle", "manteno", "quincy"}
    assert STATEWIDE_IDVA_RULES["financial_rules"]["monthly_max_usd"] == 1659
    assert STATEWIDE_IDVA_RULES["financial_rules"]["assets_excluded"] is True

    # 2. Spouses & Independent Living allowed ONLY at Quincy and Anna
    for home_id in ("quincy", "anna"):
        res_spouse = evaluate_intake_rules(home_id=home_id, applicant_type="spouse", care_level="independent_living")
        assert res_spouse["status"] == "ELIGIBLE"
        assert "sign in and out" in res_spouse["leave_policy"].lower()

    for home_id in ("chicago", "lasalle", "manteno"):
        res_spouse = evaluate_intake_rules(home_id=home_id, applicant_type="spouse", care_level="skilled_nursing")
        assert res_spouse["status"] == "REDIRECT_HOME"
        suggested_ids = {s["id"] for s in res_spouse["suggested_homes"]}
        assert suggested_ids == {"quincy", "anna"}

        res_ind = evaluate_intake_rules(home_id=home_id, applicant_type="veteran", care_level="independent_living")
        assert res_ind["status"] == "REDIRECT_HOME"
        assert {s["id"] for s in res_ind["suggested_homes"]} == {"quincy", "anna"}

    # 3. Gold Star Family eligible at ALL 5 homes (for Skilled Nursing)
    for home_id in HOME_PROFILES:
        res_gs = evaluate_intake_rules(home_id=home_id, applicant_type="gold_star_parent", care_level="skilled_nursing")
        assert res_gs["status"] == "ELIGIBLE"

    # 4. Anna has no standalone dedicated Memory Care -> recommends Quincy, LaSalle, Chicago, Manteno
    res_anna_mc = evaluate_intake_rules(home_id="anna", applicant_type="veteran", care_level="memory_care")
    assert res_anna_mc["status"] == "REDIRECT_HOME"
    assert {s["id"] for s in res_anna_mc["suggested_homes"]} == {"quincy", "lasalle", "chicago", "manteno"}

    # 5. Manteno Prince Home is temporarily closed for renovation with 4AID-VET referral
    res_prince = evaluate_intake_rules(home_id="manteno", applicant_type="veteran", care_level="prince_home")
    assert res_prince["status"] == "PROGRAM_PAUSED"
    assert "4AID-VET" in res_prince["detail"]

    # 6. Hard statewide clinical exclusions (psychiatric, substance abuse, ventilator) & ACDUTRA guard
    res_vent = evaluate_intake_rules(
        home_id="quincy",
        applicant_type="veteran",
        care_level="skilled_nursing",
        signals={"clinical_exclusions": ["ventilator"]},
    )
    assert res_vent["status"] == "EXCLUDED"

    res_acdutra = evaluate_intake_rules(
        home_id="lasalle",
        applicant_type="veteran",
        care_level="skilled_nursing",
        signals={"acdutra_only": True},
    )
    assert res_acdutra["status"] == "EXCLUDED"

    # 7. VA 70%+ service-connected disability -> $0/month under 38 CFR § 51.41
    res_va70 = evaluate_intake_rules(
        home_id="chicago",
        applicant_type="veteran",
        care_level="skilled_nursing",
        signals={"va_rating_pct": 80, "active_duty_verified": True, "il_residency_verified": True},
    )
    assert res_va70["status"] == "ELIGIBLE"
    assert "$0/month" in res_va70["estimated_monthly_fee_note"]


def test_pa_100_0632_infectious_disease_24h_notification_threshold() -> None:
    below = evaluate_infectious_disease_notice(1, "Illinois Veterans' Home at Manteno")
    assert below["triggered"] is False
    assert below["sla_hours"] is None

    at_threshold = evaluate_infectious_disease_notice(2, "Illinois Veterans' Home at Manteno")
    assert at_threshold["triggered"] is True
    assert at_threshold["sla_hours"] == 24
    assert len(at_threshold["required_actions"]) == 4
