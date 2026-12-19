"""Official Illinois Veterans' Homes (IDVA) Statewide & Per-Home Rules Engine.

Consolidated directly from official Illinois Department of Veterans' Affairs sources:
  - Illinois Veterans' Homes Hub (`veterans.illinois.gov/services-benefits/homes/homes.html`)
  - Official Homes FAQ (`homes-faq.html`) & 2026 Admission Application (`Forms 26-1803 & 25-2100`)
  - Infectious Disease Notification Mandate (`P.A. 100-0632`, `notifications.html`)
  - Individual Home Profiles: Anna, Chicago, LaSalle, Manteno (+ Prince Home), and Quincy

Pure deterministic rules — zero network calls, zero mocking, zero PHI storage.
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Official Statewide IDVA Statutory Rules & Care Philosophy
# ---------------------------------------------------------------------------
STATEWIDE_IDVA_RULES: dict[str, Any] = {
    "statutes": [
        "20 ILCS 2805/2.01 (Illinois Veterans' Homes Eligibility)",
        "210 ILCS 45/2-213 (Pre-Admission Immunizations)",
        "P.A. 100-0632 (24-Hour Infectious Disease Notification)",
        "38 CFR § 51.41 (VA 70%+ Service-Connected Maintenance Exemption)",
        "95 Ill. Admin. Code Part 108 (Income-Based Maintenance Fee)",
    ],
    "care_pillars": [
        {
            "title": "Medical Care",
            "summary": "24/7 skilled nursing, on-site physician oversight, pharmacy, and restorative PT, OT & Speech therapy.",
        },
        {
            "title": "Nutrition",
            "summary": "Three dietician-planned meals daily plus snacks tailored to individual clinical and cultural needs.",
        },
        {
            "title": "Programs",
            "summary": "Engaging recreation, outings, restorative therapy, and resident community activities.",
        },
        {
            "title": "Connections",
            "summary": "Camaraderie among fellow veterans, family partnership, and on-site Veterans Service Officer support.",
        },
    ],
    "military_eligibility": {
        "min_active_duty_days": 1,
        "acdutra_qualifies": False,
        "wartime_priority": True,
        "summary": (
            "Honorably discharged U.S. Armed Forces veteran with at least 1 day of active duty "
            "(ACDUTRA / active duty for training / weekend drills do not qualify). Wartime / hostile-fire "
            "veterans with campaign or expeditionary medals receive waitlist priority; peacetime service "
            "requires at least 1 year of honorable active duty."
        ),
    },
    "residency_rule": {
        "continuous_il_months": 12,
        "summary": (
            "Entered the U.S. Armed Forces as an Illinois resident (service credited to Illinois) "
            "OR resided continuously in Illinois for at least 12 consecutive months immediately prior to application."
        ),
    },
    "hard_clinical_exclusions": {
        "psychiatric": "Acute or specialized psychiatric care",
        "substance_abuse": "Active substance abuse treatment",
        "ventilator": "Ventilator-dependent respiratory care",
    },
    "financial_rules": {
        "inability_to_pay_never_denies": True,
        "monthly_max_usd": 1659,
        "assets_excluded": True,
        "va_70_plus_monthly_usd": 0,
        "medicare_ab_mandatory": True,
        "aid_and_attendance_note": (
            "Veterans receiving USDVA Aid & Attendance pay a separate monthly charge equal to their exact "
            "VA Aid & Attendance allowance."
        ),
        "included_in_fee": [
            "Furnished room & bath",
            "24/7 nursing & on-site physician care",
            "Medications & medical treatments",
            "Transportation to VA Medical Center",
            "On-site PT, OT, Speech & restorative nursing",
            "3 daily meals, snacks, laundry & activities",
        ],
        "excluded_from_fee": [
            "Personal clothing & toiletries",
            "Eyeglasses, hearing aids & dentures",
            "Wheelchairs, walkers & personal DME",
            "Prostheses, braces, phone service & dental care",
        ],
    },
    "leave_of_absence": {
        "skilled_nursing": {
            "physician_order_required": True,
            "max_consecutive_days": 30,
            "max_calendar_year_days": 60,
            "fee_continues": True,
            "summary": (
                "Skilled Nursing leaves require a physician's order, up to 30 consecutive days and "
                "60 days per calendar year (monthly maintenance charge continues during absence)."
            ),
        },
        "independent_living": {
            "physician_order_required": False,
            "summary": (
                "Independent Living / Domiciliary residents (Anna & Quincy) simply sign in and out — "
                "no physician order is required."
            ),
        },
    },
    "waitlist_policy": (
        "Strictly first-come, first-served by care level and bed availability with no exceptions. "
        "Wartime conflict veterans receive priority over peacetime veterans, and eligible veterans "
        "receive priority over qualifying spouses."
    ),
    "move_in_requirements": {
        "prior_to_review": [
            "Signed 2026 Application for Admission (Form 26-1803)",
            "DD-214 / Certificate of Honorable Discharge",
            "Clinician-signed 4-page Health Questionnaire (Form 25-2100)",
            "Recent H&P or Hospital Discharge Summary",
            "Most recent 90 days of nursing progress notes (if hospitalized or in a facility)",
            "Advance Directives, Healthcare/Financial POA, Guardianship, or Living Will",
        ],
        "upon_admission": [
            "Medicare Part A & Part B cards plus supplemental insurance",
            "Household income verification (assets excluded)",
            "Immunizations: TB/Mantoux, Pneumococcal (210 ILCS 45/2-213), Influenza, Tdap, Shingles & COVID-19",
            "10-day supply of current medications in original labeled containers",
            "10-day clothing supply & personal mobility/sensory equipment (walker, glasses, hearing aids)",
        ],
    },
    "admissions_steps": [
        "1. Application & Clinical Intake",
        "2. Adjutant Military & IL Residency Verification",
        "3. Medical Officer Clinical Evaluation & Care Level",
        "4. Administrator Investigation & Approval",
        "5. First-Come, First-Served Waitlist Placement",
        "6. Pre-Admission Immunizations, Medicare A/B & Directives",
        "7. Maintenance Agreement & Move-In (10-Day Meds & Clothing)",
    ],
    "pa_100_0632": {
        "statute": "P.A. 100-0632",
        "resident_threshold": 2,
        "window_days": 30,
        "notification_sla_hours": 24,
        "required_actions": [
            "Written notice to every resident and designated emergency contact",
            "Conspicuous notice posted at the home's main entrance",
            "Written notification submitted to IDVA and Illinois Dept. of Public Health (IDPH)",
            "Public infectious disease notice posted on veterans.illinois.gov",
        ],
    },
}


# ---------------------------------------------------------------------------
# Official Per-Home Profiles (All 5 Illinois Veterans' Homes)
# ---------------------------------------------------------------------------
HOME_PROFILES: dict[str, dict[str, Any]] = {
    "quincy": {
        "id": "quincy",
        "short_name": "Quincy Home",
        "full_name": "Illinois Veterans' Home at Quincy",
        "founded_year": 1886,
        "campus_acres": 210,
        "region": "Western Illinois (Adams County)",
        "street_address": "1707 N. 12th Street, Quincy, IL 62301",
        "admissions_phone": "(217) 640-2488 • (217) 222-8641, x02454",
        "admissions_fax": "(217) 222-8641 (Attn: Office of the Adjutant)",
        "official_capacity_summary": "210 Private Skilled Nursing & Memory Care Rooms + 88 Independent Living Apartments",
        "care_levels": ["skilled_nursing", "memory_care", "independent_living"],
        "care_level_labels": ["Skilled Nursing", "Memory Care", "Independent Living"],
        "accepts_spouses": True,
        "accepts_gold_star": True,
        "has_dedicated_memory_care": True,
        "has_independent_living": True,
        "prince_home_status": None,
        "campus_tagline": "210 Private Skilled Nursing & Memory Care Rooms • 88 Independent Living Apartments • Spouses Welcome",
        "highlights": [
            "2025 New 210 Private LTC Rooms & Baths",
            "88 Studio/1BR Independent Living Apts",
            "Hydraulic Heated Therapy Pool",
            "All Wars Museum, Deer Park & Sunset Cemetery",
        ],
        "unique_rules": [
            "Full continuum on one 210-acre campus: Skilled Nursing, Memory Care, and Independent Living (Domiciliary).",
            "Admits qualifying spouses, widows, and widowers (eligible veterans receive waitlist priority).",
            "Independent Living residents must manage daily self-care (ADLs) and sign in/out without a physician leave order.",
        ],
    },
    "manteno": {
        "id": "manteno",
        "short_name": "Manteno Home",
        "full_name": "Illinois Veterans' Home at Manteno",
        "founded_year": 1986,
        "campus_acres": 122,
        "region": "Northeast Illinois (Kankakee County)",
        "street_address": "One Veterans Drive, Manteno, IL 60950",
        "admissions_phone": "(815) 907-3506 • (815) 468-6581, x226",
        "admissions_fax": "(815) 468-8972",
        "official_capacity_summary": "304 Skilled Nursing Beds • Prince Home (15 Private Rooms — Renovating for Unhoused Women Veterans)",
        "care_levels": ["skilled_nursing", "memory_care"],
        "care_level_labels": ["Skilled Nursing", "Specialty Memory Care"],
        "accepts_spouses": False,
        "accepts_gold_star": True,
        "has_dedicated_memory_care": True,
        "has_independent_living": False,
        "prince_home_status": "RENOVATING_PAUSED",
        "prince_home_note": (
            "Prince Home (15 private bedrooms) is temporarily closed for renovation into a premier residential "
            "center for unhoused women veterans. Refer veterans experiencing homelessness immediately to the "
            "VA National Call Center at (877) 4AID-VET (877-424-3838)."
        ),
        "campus_tagline": "304 Skilled Beds • Specialty Memory Care • 122-Acre Campus (Prince Home Renovating)",
        "highlights": [
            "304 Skilled Nursing Beds (Largest Single Building)",
            "Scenic Lake & Covered 4-Season Porches",
            "On-site Chapel, Bank, Barber & Library",
            "Prince Home Renovating for Unhoused Women Veterans",
        ],
        "unique_rules": [
            "Skilled Nursing and specialty memory care only — no Independent Living apartments.",
            "Admits Veterans and Gold Star Families only — refer non-veteran spouses to Quincy or Anna.",
            "Prince Home homeless veteran residential program is temporarily paused during renovation — refer to (877) 4AID-VET.",
        ],
    },
    "lasalle": {
        "id": "lasalle",
        "short_name": "LaSalle Home",
        "full_name": "Illinois Veterans' Home at LaSalle",
        "founded_year": 1990,
        "campus_acres": 18,
        "region": "North-Central Illinois (LaSalle County)",
        "street_address": "1015 O'Conor Avenue, LaSalle, IL 61301",
        "admissions_phone": "(815) 410-8375",
        "admissions_fax": "(815) 223-5815",
        "official_capacity_summary": "190 Skilled Nursing Beds (Includes Dedicated Alzheimer's & Dementia Special Care Rooms)",
        "care_levels": ["skilled_nursing", "memory_care"],
        "care_level_labels": ["Skilled Nursing", "Dedicated Memory Care"],
        "accepts_spouses": False,
        "accepts_gold_star": True,
        "has_dedicated_memory_care": True,
        "has_independent_living": False,
        "prince_home_status": None,
        "campus_tagline": "190 Skilled Beds • Dedicated Alzheimer's & Memory Care • Peace Garden Campus",
        "highlights": [
            "Dedicated Alzheimer's & Dementia Special Care",
            "35% of Staff With 10+ Years Tenure",
            "Peace Garden & Therapeutic Courtyards",
            "On-site Bank, Barber & Library",
        ],
        "unique_rules": [
            "Skilled Nursing and dedicated Alzheimer's/Dementia Special Care only — no Independent Living apartments.",
            "Admits Veterans and Gold Star Families only — refer non-veteran spouses to Quincy or Anna.",
            "Strict first-come, first-served waitlist by care level with wartime veteran priority.",
        ],
    },
    "chicago": {
        "id": "chicago",
        "short_name": "Chicago Home",
        "full_name": "Illinois Veterans' Home at Chicago",
        "founded_year": 2022,
        "campus_acres": 7,
        "region": "Cook County / Northwest Chicago",
        "street_address": "4250 N. Oak Park Ave., Chicago, IL 60634",
        "admissions_phone": "(773) 794-3763",
        "admissions_fax": "(872) 304-6738",
        "official_capacity_summary": "200 Skilled Nursing Beds — 100% Private Single-Occupancy Rooms & Baths in Residential Pods",
        "care_levels": ["skilled_nursing", "memory_care"],
        "care_level_labels": ["Skilled Nursing", "Memory Care"],
        "accepts_spouses": False,
        "accepts_gold_star": True,
        "has_dedicated_memory_care": True,
        "has_independent_living": False,
        "prince_home_status": None,
        "campus_tagline": "200 Private Pod Rooms • Skilled Nursing & Memory Care • Urban Open-Concept Home",
        "highlights": [
            "100% Private Single-Occupancy Rooms & Baths",
            "Open-Concept Residential Community Pods",
            "Dedicated Memory Care & Rehab Center",
            "On-site VSO, Bank, Barber & Library",
        ],
        "unique_rules": [
            "Skilled Nursing and Memory Care only — no Independent Living apartments.",
            "Admits Veterans and Gold Star Families only — refer non-veteran spouses to Quincy or Anna.",
            "Modern urban residential pod design (opened 2022) with private room and bath for every resident.",
        ],
    },
    "anna": {
        "id": "anna",
        "short_name": "Anna Home",
        "full_name": "Illinois Veterans' Home at Anna",
        "founded_year": 1994,
        "campus_acres": 16,
        "region": "Southern Illinois (Union County)",
        "street_address": "792 N. Main Street, Anna, IL 62906",
        "admissions_phone": "(618) 833-5394",
        "admissions_fax": "(618) 833-3603",
        "official_capacity_summary": "50 Skilled Nursing Beds + 6 Independent Living / Domiciliary Apartments (12 Residents)",
        "care_levels": ["skilled_nursing", "independent_living"],
        "care_level_labels": ["Skilled Nursing", "Independent Living"],
        "accepts_spouses": True,
        "accepts_gold_star": True,
        "has_dedicated_memory_care": False,
        "has_independent_living": True,
        "prince_home_status": None,
        "campus_tagline": "50 Skilled Beds + 6 Independent Apts • Spouses Welcome • Tight-Knit Southern IL Home",
        "highlights": [
            "50 Skilled Nursing Beds + 6 Independent Apts",
            "Qualifying Spouses, Widows & Widowers Welcome",
            "On-site VSO, Fishing Pond & Walking Paths",
            "Smallest, Close-Knit 16-Acre Campus",
        ],
        "unique_rules": [
            "Admits qualifying spouses, widows, and widowers (eligible veterans receive waitlist priority).",
            "Independent Living residents must perform daily self-care (ADLs) independently and sign in/out without MD leave orders.",
            "No standalone dedicated Memory Care unit — refer specialized dementia care to Quincy, LaSalle, Chicago, or Manteno.",
        ],
    },
}

APPLICANT_LABELS: dict[str, str] = {
    "veteran": "Veteran",
    "spouse": "Spouse / Widow(er)",
    "gold_star_parent": "Gold Star Family",
}

CARE_LEVEL_LABELS: dict[str, str] = {
    "skilled_nursing": "Skilled Nursing",
    "memory_care": "Memory Care",
    "independent_living": "Independent Living",
    "prince_home": "Prince Home (Homeless Program)",
}

ADMISSION_STAGES: list[dict[str, str]] = [
    {
        "code": "PACKET_SUBMITTED",
        "label": "Packet Submitted",
        "short_label": "Submitted",
        "description": "Official packet (IL 497-0290 & IL 497-0462) delivered to the Home's Office of the Adjutant for completeness gate check.",
    },
    {
        "code": "ADJUTANT_REVIEW",
        "label": "Adjutant Review",
        "short_label": "Adjutant",
        "description": "Office of the Adjutant verifying honorable active duty, Illinois residency (20 ILCS 2805/2.01), and 5-year asset transfer check (§ 108.60).",
    },
    {
        "code": "ARC_CLINICAL_REVIEW",
        "label": "ARC Clinical Review",
        "short_label": "ARC Review",
        "description": "Application Review Committee assessing level of care, clinical scope, PASRR, and behavioral screening (§ 340.1310).",
    },
    {
        "code": "WAITLISTED",
        "label": "Waitlisted",
        "short_label": "Waitlist",
        "description": "ISP UCIA & Identified Offender screening cleared, written acceptance sent, and applicant placed in chronological priority-tier order.",
    },
    {
        "code": "BED_OFFERED",
        "label": "Bed Offered",
        "short_label": "Bed Offer",
        "description": "Bed available — coordinating 60-day H&P / 90-day clinical notes refresh and Business Office Part 108 fee review.",
    },
    {
        "code": "ADMITTED",
        "label": "Admitted",
        "short_label": "Admitted",
        "description": "Resident contract executed (§ 340.1420), VA Form 10-10EZ/10-10SH filed, and active nursing floor chart opened.",
    },
    {
        "code": "WITHDRAWN_ADMITTED_ELSEWHERE",
        "label": "Closed (Admitted Elsewhere)",
        "short_label": "Closed",
        "description": "Application closed automatically after veteran accepted admission at another Illinois Veterans' Home.",
    },
    {
        "code": "WITHDRAWN_BY_APPLICANT",
        "label": "Withdrawn by Applicant",
        "short_label": "Withdrawn",
        "description": "Application withdrawn at the request of the veteran or authorized representative.",
    },
]

STAGE_META_BY_CODE: dict[str, dict[str, str]] = {s["code"]: s for s in ADMISSION_STAGES}


def get_home_profile(home_id: str) -> dict[str, Any]:
    """Return official profile metadata for a given Illinois Veterans' Home."""
    key = (home_id or "quincy").strip().lower()
    return HOME_PROFILES.get(key, HOME_PROFILES["quincy"])


def get_statutory_pathway(home_id: str) -> str:
    """Return the Illinois statutory admission pathway for the target home (20 ILCS 2805/2.01)."""
    key = (home_id or "quincy").strip().lower()
    if key in ("anna", "quincy"):
        return "20 ILCS 2805/2.01(d) — Nursing & Domiciliary (Veterans, Spouses & Gold Star)"
    return "20 ILCS 2805/2.01(e) — Skilled Nursing & Memory Care (Veterans & Gold Star)"


def compute_priority_tier(applicant_type: str, wartime_priority: bool) -> dict[str, Any]:
    """Compute statutory waitlist priority tier under 20 ILCS 2805/2.01(f), (h) and 38 CFR § 51.210(d)."""
    app_type = (applicant_type or "veteran").strip().lower()
    if app_type == "veteran" and wartime_priority:
        return {
            "tier": 1,
            "short_label": "Tier 1 • Wartime Veteran",
            "label": "Tier 1 — Wartime / Conflict Veteran Priority",
            "statute": "20 ILCS 2805/2.01(f)",
        }
    if app_type == "veteran":
        return {
            "tier": 2,
            "short_label": "Tier 2 • Eligible Veteran",
            "label": "Tier 2 — Eligible Peacetime Veteran",
            "statute": "20 ILCS 2805/2.01(b)",
        }
    if app_type == "spouse":
        return {
            "tier": 3,
            "short_label": "Tier 3 • Spouse / Widow(er)",
            "label": "Tier 3 — Qualifying Spouse / Widow(er) (Anna & Quincy)",
            "statute": "20 ILCS 2805/2.01(h) & 2.02",
        }
    return {
        "tier": 3,
        "short_label": "Tier 3 • Gold Star Family",
        "label": "Tier 3 — Gold Star Family (Vacant Bed • ≥75% Veteran Floor)",
        "statute": "20 ILCS 2805/2.01 & 38 CFR § 51.210(d)",
    }


def estimate_monthly_fee_summary(va_rating_pct: int, care_level: str) -> str:
    """Return statutory maintenance charge summary under 95 IAC Part 108 & 38 CFR § 51.41."""
    care = (care_level or "skilled_nursing").strip().lower()
    if int(va_rating_pct or 0) >= 70 and care != "independent_living":
        return "$0/mo — Exempt under 38 CFR § 51.41 (70%–100% VA Service-Connected)"
    return "Income-only (90% net income up to $1,659/mo cap; assets excluded — 95 IAC Part 108)"


def check_home_fit(
    home_id: str,
    applicant_type: str = "veteran",
    care_level: str = "skilled_nursing",
) -> dict[str, Any]:
    """Deterministically verify whether a single Illinois Veterans' Home fits applicant & care level."""
    home = get_home_profile(home_id)
    app_type = (applicant_type or "veteran").strip().lower()
    care = (care_level or "skilled_nursing").strip().lower()

    reasons: list[str] = []
    if care == "prince_home":
        reasons.append("Prince Home is temporarily paused for renovation (refer to 877-4AID-VET).")
    if app_type == "spouse" and not home["accepts_spouses"]:
        reasons.append("Admits Veterans & Gold Star Families only (Spouses served at Quincy & Anna).")
    if care == "independent_living" and not home["has_independent_living"]:
        reasons.append("Skilled Nursing & Memory Care only (Independent Living at Quincy & Anna).")
    if care == "memory_care" and not home["has_dedicated_memory_care"]:
        reasons.append("No standalone Memory Care unit (consider Quincy, LaSalle, Chicago, or Manteno).")

    return {
        "home_id": home["id"],
        "short_name": home["short_name"],
        "full_name": home["full_name"],
        "eligible": len(reasons) == 0,
        "reason": " ".join(reasons) if reasons else f"Eligible for {CARE_LEVEL_LABELS.get(care, care)}",
        "statutory_pathway": get_statutory_pathway(home["id"]),
        "admissions_phone": home["admissions_phone"],
    }


def evaluate_multi_home_intake(
    selected_homes: list[str],
    applicant_type: str = "veteran",
    care_level: str = "skilled_nursing",
    signals: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate eligibility across all 5 Illinois Veterans' Homes for multi-home packet dispatch."""
    per_home_fit = {
        hid: check_home_fit(hid, applicant_type=applicant_type, care_level=care_level)
        for hid in ("quincy", "lasalle", "manteno", "chicago", "anna")
    }
    clean_selected = [h for h in selected_homes if h in per_home_fit]
    if not clean_selected:
        clean_selected = ["quincy"]

    eligible_selected = [h for h in clean_selected if per_home_fit[h]["eligible"]]
    ineligible_selected = [per_home_fit[h] for h in clean_selected if not per_home_fit[h]["eligible"]]
    all_eligible_homes = [per_home_fit[h] for h in ("quincy", "lasalle", "manteno", "chicago", "anna") if per_home_fit[h]["eligible"]]

    sig = signals or {}
    exclusions = [str(x).lower() for x in (sig.get("clinical_exclusions") or [])]
    acdutra_only = bool(sig.get("acdutra_only", False))
    priority = compute_priority_tier(applicant_type, bool(sig.get("wartime_priority", False)))
    fee_summary = estimate_monthly_fee_summary(int(sig.get("va_rating_pct") or 0), care_level)

    return {
        "selected_homes": clean_selected,
        "eligible_selected_homes": eligible_selected,
        "ineligible_selected_homes": ineligible_selected,
        "all_eligible_homes": all_eligible_homes,
        "per_home_fit": per_home_fit,
        "can_submit_all_selected": (
            len(eligible_selected) > 0
            and len(ineligible_selected) == 0
            and not exclusions
            and not (acdutra_only and applicant_type == "veteran")
        ),
        "priority_tier": priority,
        "estimated_monthly_fee": fee_summary,
    }


def evaluate_infectious_disease_notice(
    cases_in_30_days: int,
    home_name: str,
    condition_label: str = "Respiratory / Droplet Precaution",
) -> dict[str, Any]:
    """Evaluate mandatory 24-hour notification workflow under Illinois P.A. 100-0632."""
    threshold = STATEWIDE_IDVA_RULES["pa_100_0632"]["resident_threshold"]
    triggered = int(cases_in_30_days) >= threshold
    return {
        "statute": "P.A. 100-0632",
        "home_name": home_name,
        "condition": condition_label,
        "cases_in_30_days": int(cases_in_30_days),
        "threshold": threshold,
        "triggered": triggered,
        "sla_hours": 24 if triggered else None,
        "headline": (
            f"P.A. 100-0632 24-Hour Notice Active — {home_name} ({cases_in_30_days} cases within 30 days)"
            if triggered
            else f"Below P.A. 100-0632 Threshold ({cases_in_30_days} case within 30 days)"
        ),
        "required_actions": [
            {
                "step": idx + 1,
                "label": action,
                "status": "Required within 24h" if triggered else "Standby",
            }
            for idx, action in enumerate(STATEWIDE_IDVA_RULES["pa_100_0632"]["required_actions"])
        ],
    }


def evaluate_intake_rules(
    home_id: str = "quincy",
    applicant_type: str = "veteran",
    care_level: str = "skilled_nursing",
    signals: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically evaluate BOTH overall statewide IDVA rules and home-specific rules.

    Returns structured eligibility status, actionable home redirect recommendations when a
    home mismatch occurs, overall statutory checks, home-specific checks, fee estimation,
    and a dynamically tailored next interview prompt for Admissions & Care staff.
    """
    sig = signals or {}
    home = get_home_profile(home_id)
    app_type = (applicant_type or "veteran").strip().lower()
    if app_type not in APPLICANT_LABELS:
        app_type = "veteran"
    care = (care_level or "skilled_nursing").strip().lower()
    if care not in CARE_LEVEL_LABELS:
        care = "skilled_nursing"

    exclusions: list[str] = [str(x).lower() for x in (sig.get("clinical_exclusions") or [])]
    acdutra_only = bool(sig.get("acdutra_only", False))
    va_rating_pct = int(sig.get("va_rating_pct") or 0)
    wartime_priority = bool(sig.get("wartime_priority", False))
    il_residency_verified = bool(sig.get("il_residency_verified", False))
    active_duty_verified = bool(sig.get("active_duty_verified", False))
    medicare_ab_verified = bool(sig.get("medicare_ab_verified", False))
    req_docs: dict[str, bool] = sig.get("required_docs") or {}
    milestones_done: set[str] = set(sig.get("milestones_completed") or [])

    # 1. Check hard statewide exclusions first (applies to ALL 5 homes)
    status = "ELIGIBLE"
    headline = f"Aligned for {home['short_name']} — {APPLICANT_LABELS[app_type]} • {CARE_LEVEL_LABELS[care]}"
    detail = (
        f"{home['full_name']} offers {CARE_LEVEL_LABELS[care]} for {APPLICANT_LABELS[app_type]} applicants. "
        f"Waitlist placement is strictly first-come, first-served by care category."
    )
    suggested_homes: list[dict[str, str]] = []

    if exclusions:
        excl_labels = [
            STATEWIDE_IDVA_RULES["hard_clinical_exclusions"].get(code, code.replace("_", " ").title())
            for code in exclusions
        ]
        status = "EXCLUDED"
        headline = "Statewide Clinical Scope Exclusion Flagged"
        detail = (
            "Illinois Veterans' Homes are not equipped for: "
            + ", ".join(excl_labels)
            + ". Please coordinate a VA Medical Center or specialty facility referral before completing admission."
        )
    elif acdutra_only and app_type == "veteran":
        status = "EXCLUDED"
        headline = "Active Duty Service Criterion Not Met (ACDUTRA Only)"
        detail = (
            "Under 20 ILCS 2805/2.01, applicants must have at least 1 day of qualifying active duty service. "
            "Active duty for training (ACDUTRA) and weekend drills alone do not establish eligibility — verify DD-214 with Adjutant."
        )
    elif care == "prince_home":
        status = "PROGRAM_PAUSED"
        headline = "Manteno Prince Home Temporarily Closed for Renovation"
        detail = HOME_PROFILES["manteno"]["prince_home_note"]
        suggested_homes = [
            {
                "id": "quincy",
                "short_name": "Quincy Home",
                "reason": "Evaluate Independent Living (88 apts) or Skilled Nursing if clinically eligible",
            },
            {
                "id": "anna",
                "short_name": "Anna Home",
                "reason": "Evaluate Independent Living (6 apts) or Skilled Nursing if clinically eligible",
            },
        ]
    else:
        # 2. Check Home-Specific Fit Rules (Spouse, Independent Living, Memory Care)
        mismatch_reasons: list[str] = []
        if app_type == "spouse" and not home["accepts_spouses"]:
            mismatch_reasons.append(
                f"{home['full_name']} admits Veterans and Gold Star Families only — qualifying spouses, widows, and widowers are admitted exclusively at Quincy and Anna."
            )
        if care == "independent_living" and not home["has_independent_living"]:
            mismatch_reasons.append(
                f"{home['full_name']} provides Skilled Nursing & Memory Care only — Independent Living (Domiciliary) apartments are offered exclusively at Quincy (88 apts) and Anna (6 apts)."
            )
        if care == "memory_care" and not home["has_dedicated_memory_care"]:
            mismatch_reasons.append(
                f"{home['full_name']} does not operate a standalone Memory Care unit — for specialized Alzheimer's or dementia care, consider Quincy, LaSalle, Chicago, or Manteno."
            )

        if mismatch_reasons:
            status = "REDIRECT_HOME"
            headline = f"{home['short_name']} Eligibility / Care-Level Redirect"
            detail = " ".join(mismatch_reasons)

            # Build smart matching Illinois Veterans' Homes list
            for candidate_id in ("quincy", "anna", "lasalle", "chicago", "manteno"):
                cand = HOME_PROFILES[candidate_id]
                if candidate_id == home["id"]:
                    continue
                if app_type == "spouse" and not cand["accepts_spouses"]:
                    continue
                if care == "independent_living" and not cand["has_independent_living"]:
                    continue
                if care == "memory_care" and not cand["has_dedicated_memory_care"]:
                    continue
                suggested_homes.append(
                    {
                        "id": cand["id"],
                        "short_name": cand["short_name"],
                        "reason": cand["campus_tagline"],
                    }
                )

    # 3. Overall Statewide Statutory Rule Checks
    docs_ready_count = sum(1 for k in ("dd214", "hp_90d", "poa_directives") if req_docs.get(k))
    fee_note = (
        "$0/month maintenance charge — Exempt under 38 CFR § 51.41 (70%–100% VA service-connected disability rating)"
        if va_rating_pct >= 70
        else "Income-only monthly fee (assets excluded), capped at $1,659/mo max; inability to pay never prevents admission"
    )

    overall_checks = [
        {
            "id": "military_service",
            "title": "Military Service & Waitlist Priority",
            "status": "alert" if acdutra_only else ("verified" if active_duty_verified else "pending"),
            "detail": (
                "ACDUTRA / training only does not qualify — verify DD-214 active duty"
                if acdutra_only
                else (
                    "Honorable active duty confirmed • Wartime waitlist priority applies"
                    if (active_duty_verified and wartime_priority)
                    else (
                        "Honorable active duty confirmed (≥1 day active duty)"
                        if active_duty_verified
                        else "Confirm ≥1 day honorable active duty (no ACDUTRA) & wartime medal priority"
                    )
                )
            ),
        },
        {
            "id": "il_residency",
            "title": "Illinois Residency (20 ILCS 2805/2.01)",
            "status": "verified" if il_residency_verified else "pending",
            "detail": (
                "Illinois residency verified (enlisted from IL or ≥12 consecutive months)"
                if il_residency_verified
                else "Verify enlisted from Illinois OR ≥12 consecutive months continuous IL residency"
            ),
        },
        {
            "id": "clinical_scope",
            "title": "Statewide Clinical Scope Check",
            "status": "alert" if exclusions else ("verified" if "health_adls" in milestones_done else "pending"),
            "detail": (
                "Exclusion flagged: " + ", ".join(exclusions)
                if exclusions
                else "Confirm no acute psychiatric, active substance abuse, or ventilator-dependent care needs"
            ),
        },
        {
            "id": "fees_medicare",
            "title": "Medicare A/B & Maintenance Fee Policy",
            "status": "verified" if medicare_ab_verified else "pending",
            "detail": fee_note,
        },
        {
            "id": "packet_docs",
            "title": "Official 2026 Application Packet & Move-In",
            "status": "verified" if docs_ready_count == 3 else "pending",
            "detail": (
                "All 3 pre-review documents attached (DD-214, H&P/90-day notes, POA/Directives); remind family of 10-day meds & clothing at move-in"
                if docs_ready_count == 3
                else f"{docs_ready_count}/3 pre-review packet docs attached (DD-214, H&P + 90-day notes, POA/Directives)"
            ),
        },
    ]

    # 4. Home-Specific Rules List
    leave_rule = (
        STATEWIDE_IDVA_RULES["leave_of_absence"]["independent_living"]["summary"]
        if care == "independent_living" and home["has_independent_living"]
        else STATEWIDE_IDVA_RULES["leave_of_absence"]["skilled_nursing"]["summary"]
    )
    home_checks = [
        {
            "id": "home_care_fit",
            "title": f"{home['short_name']} Care Levels",
            "status": "alert" if status in ("REDIRECT_HOME", "PROGRAM_PAUSED") else "verified",
            "detail": home["official_capacity_summary"],
        },
        {
            "id": "home_applicant_fit",
            "title": "Applicant Category Rule",
            "status": "alert" if (app_type == "spouse" and not home["accepts_spouses"]) else "verified",
            "detail": (
                "Admits Veterans, Qualifying Spouses/Widow(er)s & Gold Star Families (veterans prioritized on waitlist)"
                if home["accepts_spouses"]
                else "Admits Veterans & Gold Star Families only (Spouses served at Quincy & Anna)"
            ),
        },
        {
            "id": "home_leave_policy",
            "title": "Leave of Absence & Campus Rule",
            "status": "verified",
            "detail": leave_rule,
        },
    ]
    if home["id"] == "manteno":
        home_checks.append(
            {
                "id": "prince_home_notice",
                "title": "Prince Home Renovation Notice",
                "status": "alert" if care == "prince_home" else "info",
                "detail": home["prince_home_note"],
            }
        )

    # 5. Dynamic Smart Next-Question Coach (tailored to overall IDVA rules + selected home!)
    next_prompt = _build_next_guided_question(
        home=home,
        app_type=app_type,
        care=care,
        status=status,
        milestones_done=milestones_done,
        req_docs=req_docs,
    )

    return {
        "home_id": home["id"],
        "home_name": home["full_name"],
        "home_short_name": home["short_name"],
        "applicant_type": app_type,
        "applicant_label": APPLICANT_LABELS[app_type],
        "care_level": care,
        "care_level_label": CARE_LEVEL_LABELS[care],
        "status": status,
        "headline": headline,
        "detail": detail,
        "suggested_homes": suggested_homes,
        "estimated_monthly_fee_note": fee_note,
        "waitlist_policy": STATEWIDE_IDVA_RULES["waitlist_policy"],
        "leave_policy": leave_rule,
        "admissions_phone": home["admissions_phone"],
        "overall_checks": overall_checks,
        "home_checks": home_checks,
        "next_prompt": next_prompt,
    }


def _build_next_guided_question(
    home: dict[str, Any],
    app_type: str,
    care: str,
    status: str,
    milestones_done: set[str],
    req_docs: dict[str, bool],
) -> dict[str, str] | None:
    """Return the highest-value next conversational prompt for Admissions & Care staff."""
    if status == "REDIRECT_HOME":
        if app_type == "spouse":
            return {
                "milestone": "home_fit",
                "label": f"{home['short_name']} Rule — Spouse Eligibility",
                "prompt": (
                    f"{home['full_name']} admits Veterans and Gold Star Families only. "
                    "Would you like me to switch this application to Quincy or Anna Veterans' Home, which welcome qualifying spouses?"
                ),
            }
        if care == "independent_living":
            return {
                "milestone": "home_fit",
                "label": f"{home['short_name']} Rule — Independent Living",
                "prompt": (
                    f"{home['full_name']} provides Skilled Nursing and Memory Care. "
                    "Would you like to evaluate Independent Living apartments at Quincy (88 units) or Anna (6 units)?"
                ),
            }
        if care == "memory_care":
            return {
                "milestone": "home_fit",
                "label": "Anna Rule — Dedicated Memory Care",
                "prompt": (
                    "Anna Veterans' Home does not have a standalone Memory Care unit. "
                    "Should we review dedicated Memory Care openings at Quincy, LaSalle, Chicago, or Manteno?"
                ),
            }

    if status == "PROGRAM_PAUSED":
        return {
            "milestone": "home_fit",
            "label": "Manteno Prince Home Notice",
            "prompt": (
                "Prince Home is currently closed for renovation into a premier center for unhoused women veterans. "
                "Let's connect right away with the VA National Call Center at (877) 4AID-VET or evaluate Skilled Nursing / Independent Living options."
            ),
        }

    if "eligibility" not in milestones_done:
        if app_type == "spouse":
            return {
                "milestone": "eligibility",
                "label": f"1. Spouse Eligibility & IL Residency ({home['short_name']})",
                "prompt": (
                    "Can we confirm the spouse's full name, continuous 12-month Illinois residency, and the veteran's honorable active-duty service details?"
                ),
            }
        if app_type == "gold_star_parent":
            return {
                "milestone": "eligibility",
                "label": f"1. Gold Star Eligibility & IL Residency ({home['short_name']})",
                "prompt": (
                    "Can we confirm the Gold Star parent's USDVA eligibility documentation and 12-month continuous Illinois residency?"
                ),
            }
        return {
            "milestone": "eligibility",
            "label": f"1. Veteran & Eligibility ({home['short_name']})",
            "prompt": "Who are we applying for today, and which military branch did they serve in?",
        }

    if "family_care" not in milestones_done:
        if care == "independent_living":
            return {
                "milestone": "family_care",
                "label": f"2. Independent Living Contact ({home['short_name']})",
                "prompt": "Who should we list as emergency contact and Power of Attorney?",
            }
        if care == "memory_care":
            return {
                "milestone": "family_care",
                "label": f"2. Memory Care Contact ({home['short_name']})",
                "prompt": "Who should we list as Healthcare Power of Attorney for Memory Care?",
            }
        return {
            "milestone": "family_care",
            "label": f"2. Family Contact & POA ({home['short_name']})",
            "prompt": "Who should we list as the main family contact or Power of Attorney?",
        }

    if "benefits_directives" not in milestones_done:
        return {
            "milestone": "benefits_directives",
            "label": "3. Medicare & VA Rating",
            "prompt": "Does the veteran have Medicare Part A and B, or a VA disability rating?",
        }

    if "health_adls" not in milestones_done:
        return {
            "milestone": "health_adls",
            "label": "4. Allergies, Meds & Mobility",
            "prompt": "Are there any medication allergies or daily prescriptions nursing should know about?",
        }

    if not all(req_docs.get(k) for k in ("dd214", "hp_90d", "poa_directives")):
        missing = []
        if not req_docs.get("dd214"):
            missing.append("DD-214")
        if not req_docs.get("hp_90d"):
            missing.append("H&P + 90-Day Notes")
        if not req_docs.get("poa_directives"):
            missing.append("POA / Directives")
        return {
            "milestone": "packet_docs",
            "label": "5. Pre-Review Packet Documents & 10-Day Move-In Checklist",
            "prompt": (
                f"We still need to attach: {', '.join(missing)}. Upon move-in, please remind the family to bring a 10-day supply of medications in original containers and 10 days of clothing."
            ),
        }

    return None


# ---------------------------------------------------------------------------
# Official State of Illinois Per-Location Packet Requirements Builder
# Aligned 1:1 with idva_veterans_homes_admission_process.md (§§ 2–6)
# ---------------------------------------------------------------------------
def _find_uploaded_for_slot(
    uploaded_media: list[dict[str, Any]],
    slot_keys: tuple[str, ...],
) -> dict[str, Any] | None:
    for item in uploaded_media or []:
        sk = str(item.get("slot_key") or item.get("document_type") or "").lower()
        fn = str(item.get("filename") or "").lower()
        if sk in slot_keys:
            return item
        if "dd214" in slot_keys and ("dd-214" in fn or "dd214" in fn):
            return item
        if "hp_90d" in slot_keys and ("hp_" in fn or "h&p" in fn or "90day" in fn or "90-day" in fn or "progress_notes" in fn):
            return item
        if "poa_directives" in slot_keys and ("poa" in fn or "livingwill" in fn or "directive" in fn):
            return item
        if "financial_insurance" in slot_keys and ("benefit" in fn or "medicare" in fn or "financial" in fn or "tax" in fn):
            return item
        if "polst" in slot_keys and "polst" in fn:
            return item
        if "immunizations_tb" in slot_keys and ("tb" in fn or "mantoux" in fn or "immun" in fn or "vaccin" in fn):
            return item
        if "dependent_proof" in slot_keys and ("marriage" in fn or "death" in fn or "gold_star" in fn or "goldstar" in fn):
            return item
        if "il497_app" in slot_keys and ("497" in fn or "application" in fn):
            return item
    return None


def build_home_packet_requirements(
    *,
    home_id: str,
    applicant_type: str = "veteran",
    care_level: str = "skilled_nursing",
    uploaded_media: list[dict[str, Any]] | None = None,
    req_docs: dict[str, Any] | None = None,
    signals: dict[str, Any] | None = None,
    form_details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the exact State of Illinois admission packet checklist for one Illinois Veterans' Home."""
    home = get_home_profile(home_id)
    app_type = (applicant_type or "veteran").strip().lower()
    if app_type not in APPLICANT_LABELS:
        app_type = "veteran"
    care = (care_level or "skilled_nursing").strip().lower()
    if care not in CARE_LEVEL_LABELS:
        care = "skilled_nursing"

    media = list(uploaded_media or [])
    rdocs = dict(req_docs or {})
    sigs = dict(signals or {})
    fdet = dict(form_details or {})

    is_anna_or_quincy = home["id"] in ("quincy", "anna")
    is_nursing_care = care in ("skilled_nursing", "memory_care") or not is_anna_or_quincy
    is_memory_care = care == "memory_care"

    statutory_standard = (
        "20 ILCS 2805/2.01(d) — Disabled & incapable of earning a living (Skilled Nursing & Domiciliary/Independent Living; Veterans, Spouses ≥5 yrs, Widows/Widowers & Gold Star Family)"
        if is_anna_or_quincy
        else "20 ILCS 2805/2.01(e) — Disability requiring licensed nursing care (Skilled Nursing & Memory Care ONLY; Veterans & Gold Star Family ONLY — no Domiciliary or non-Gold-Star Spouses)"
    )

    state_and_va_forms: list[dict[str, str]] = [
        {
            "code": "IL 497-0290",
            "title": "Application for Admission to an Illinois Veterans Home",
            "completed_by": "Applicant or Authorized POA / Legal Guardian",
            "status": "Auto-Assembled from Intake",
        },
        {
            "code": "IL 497-0462",
            "title": "Health Questionnaire (4-Page Clinical Screening)",
            "completed_by": "Licensed Physician, CNP, or PA (Mandatory Completeness Gate)",
            "status": "Requires Provider Signature + H&P",
        },
        {
            "code": "VA Form 10-10EZ & 10-10SH",
            "title": "Federal VA Health Enrollment & State Home Medical Certification",
            "completed_by": "Veteran / IDVA Medical Staff -> VA Medical Center (38 CFR Part 51)",
            "status": "Filed at Admission for VA Per Diem / 70%+ Rate",
        },
    ]
    if is_anna_or_quincy and app_type == "spouse":
        state_and_va_forms.append(
            {
                "code": "20 ILCS 2805/2.05",
                "title": "Resident Spouse Trust Account Authorization",
                "completed_by": "Veteran Spouse & Facility Business Office (Anna/Quincy Only)",
                "status": "Required Prior to Move-In",
            }
        )

    dd214_file = _find_uploaded_for_slot(media, ("dd214",))
    hp_file = _find_uploaded_for_slot(media, ("hp_90d",))
    imm_file = _find_uploaded_for_slot(media, ("immunizations_tb",))
    fin_file = _find_uploaded_for_slot(media, ("financial_insurance", "va_benefits"))
    poa_file = _find_uploaded_for_slot(media, ("poa_directives",))
    polst_file = _find_uploaded_for_slot(media, ("polst",))
    dep_file = _find_uploaded_for_slot(media, ("dependent_proof",))

    tb_extracted_in_hp = bool(
        hp_file
        and (
            "tb" in str(hp_file.get("meta") or "").lower()
            or "vaccin" in str(hp_file.get("meta") or "").lower()
            or "vaccinations" in (hp_file.get("fields_updated") or [])
        )
    )
    medicare_or_va_in_hp = bool(
        hp_file
        and (
            "va " in str(hp_file.get("meta") or "").lower()
            or "va_rating_pct" in (hp_file.get("fields_updated") or [])
        )
    )

    def _file_ref(f: dict[str, Any] | None) -> dict[str, Any] | None:
        if not f:
            return None
        return {
            "id": f.get("id", ""),
            "filename": f.get("filename", ""),
            "url": f.get("url", ""),
            "version": f.get("version", 1),
            "uploaded_at": f.get("uploaded_at", ""),
            "size_kb": f.get("size_kb", 0),
        }

    req_items: list[dict[str, Any]] = [
        {
            "key": "dd214",
            "upload_slot": "dd214",
            "title": "DD Form 214 (or Official Report of Separation)",
            "statute": "20 ILCS 2805/2.01",
            "validity": "Certified / legible copy (honorable discharge, active duty dates & IL accreditation)",
            "required": True,
            "verified": bool(dd214_file or rdocs.get("dd214")),
            "uploaded_file": _file_ref(dd214_file),
            "note": "Verifies honorable discharge, wartime priority tier (§ 2.01(f)), and Illinois service credit.",
        },
        {
            "key": "hp_60d",
            "upload_slot": "hp_90d",
            "title": "Recent History & Physical (H&P) or Hospital Discharge Summary",
            "statute": "IL 497-0462 Mandatory Gate",
            "validity": "Signed by MD/DO/CNP/PA within past 60 days (incomplete packets will not be reviewed)",
            "required": True,
            "verified": bool(hp_file or rdocs.get("hp_90d")),
            "uploaded_file": _file_ref(hp_file),
            "note": "Required clinical foundation for ARC care-level determination.",
        },
    ]

    if is_nursing_care:
        req_items.append(
            {
                "key": "snf_90d",
                "upload_slot": "hp_90d",
                "title": "90-Day Skilled Nursing Clinical Pack (Nursing Notes, Care Plan, PT/OT/ST & MDS)",
                "statute": "77 Ill. Adm. Code § 340.1310",
                "validity": "Most recent 90 days (mandatory for Skilled Nursing & Memory Care at " + home["short_name"] + ")",
                "required": True,
                "verified": bool(hp_file or rdocs.get("hp_90d")),
                "uploaded_file": _file_ref(hp_file),
                "note": "Validates nursing acuity, staffing fit, and behavioral program capability (§ 340.1310(c)).",
            }
        )

    req_items.append(
        {
            "key": "immunizations_tb",
            "upload_slot": "immunizations_tb",
            "title": "Immunization & 2-Step TB / Mantoux Screening Records",
            "statute": "210 ILCS 45/2-213 • § 340.1500(b)",
            "validity": "2-Step TB/Mantoux (+ CXR if indicated), Pneumococcal/Prevnar, Flu, COVID-19, Tdap, Shingles & MDRO/C-Diff status",
            "required": True,
            "verified": bool(imm_file or tb_extracted_in_hp or rdocs.get("immunizations_tb")),
            "uploaded_file": _file_ref(imm_file or (hp_file if tb_extracted_in_hp else None)),
            "note": "Included in uploaded H&P clinical pack or upload standalone immunization/TB sheet.",
        }
    )

    req_items.append(
        {
            "key": "financial_insurance",
            "upload_slot": "financial_insurance",
            "title": "Financial, Insurance & 5-Year Asset Look-Back Package",
            "statute": "95 Ill. Adm. Code Part 108 (§ 108.60)",
            "validity": "Medicare A/B & supplemental cards, VA Disability Rating letter, SSA/pension/bank statements & tax returns",
            "required": True,
            "verified": bool(
                fin_file
                or rdocs.get("financial_insurance")
                or (sigs.get("medicare_ab_verified") and int(sigs.get("va_rating_pct") or 0) > 0)
            ),
            "uploaded_file": _file_ref(fin_file or (hp_file if medicare_or_va_in_hp else None)),
            "note": "Income-only fee (90% countable income up to cap; $0/mo for 70%–100% SC nursing care under 38 CFR § 51.41; 5-yr transfer check).",
        }
    )

    req_items.append(
        {
            "key": "poa_directives",
            "upload_slot": "poa_directives",
            "title": "Legal Authority & Advance Directives (POA, Guardianship, Living Will & POLST)",
            "statute": "755 ILCS 45 • 755 ILCS 35",
            "validity": "Executed Healthcare & Property POA, Guardianship Letters (if applicable), Living Will & original POLST scan",
            "required": True,
            "verified": bool(poa_file or polst_file or rdocs.get("poa_directives")),
            "uploaded_file": _file_ref(poa_file or polst_file),
            "note": "POLST checkboxes are always verified visually by RN/MD — never auto-decided by AI.",
        }
    )

    if is_memory_care and home["has_dedicated_memory_care"]:
        req_items.append(
            {
                "key": "memory_care_eval",
                "upload_slot": "hp_90d",
                "title": "Dementia / Cognitive Assessment & Behavioral Safety Plan",
                "statute": "77 Ill. Adm. Code § 340.1310(c)",
                "validity": "Current neurology/geriatric cognitive evaluation for secured Memory Care placement at " + home["short_name"],
                "required": True,
                "verified": bool(hp_file or rdocs.get("hp_90d")),
                "uploaded_file": _file_ref(hp_file),
                "note": "Confirms secured Memory Care unit fit and non-combative behavioral support plan.",
            }
        )

    if app_type == "spouse":
        req_items.append(
            {
                "key": "dependent_proof",
                "upload_slot": "dependent_proof",
                "title": "Certified Marriage Certificate (≥ 5 Years) / Death Certificate & Support Affidavit",
                "statute": "20 ILCS 2805/2.02, 2.05 • 95 Ill. Adm. Code §§ 107.20–107.30",
                "validity": "Certified vital records proving ≥ 5-year marriage (or surviving spouse) + 1-year IL residency + inability to earn a living",
                "required": True,
                "verified": bool(dep_file or rdocs.get("dependent_proof")),
                "uploaded_file": _file_ref(dep_file),
                "note": "Required specifically at Anna & Quincy (the only two homes admitting non-Gold-Star spouses/widows).",
            }
        )
    elif app_type == "gold_star_parent":
        req_items.append(
            {
                "key": "dependent_proof",
                "upload_slot": "dependent_proof",
                "title": "USDVA Gold Star Family Eligibility Determination & 1-Year IL Residency Proof",
                "statute": "20 ILCS 2805/2.02a",
                "validity": "Official USDVA Gold Star determination letter + 12-month continuous Illinois residency",
                "required": True,
                "verified": bool(dep_file or rdocs.get("dependent_proof")),
                "uploaded_file": _file_ref(dep_file),
                "note": "Eligible at all 5 Illinois Veterans' Homes (subject to veterans-first priority & 75% VA veteran occupancy floor).",
            }
        )

    admission_day_gates = [
        {
            "title": "ISP UCIA Criminal History & Sex Offender / Identified Offender Screening",
            "statute": "210 ILCS 45/2-201.5 • § 340.1305",
            "timing": "Completed within 30 days prior to admission or within 24 hours after admission",
        },
        {
            "title": "Mandatory Physician Admission Physical Examination",
            "statute": "77 Ill. Adm. Code § 340.1500(b)",
            "timing": "Within 5 days prior to admission OR within 72 hours after admission (height, weight, TB & skin check)",
        },
        {
            "title": "Written Resident Admission Contract",
            "statute": "77 Ill. Adm. Code § 340.1420",
            "timing": "Executed BEFORE admission (15-day guardianship petition exception for incapacitated applicants)",
        },
    ]
    if is_nursing_care:
        admission_day_gates.insert(
            0,
            {
                "title": "PASRR Level I / Level II Preadmission Screening",
                "statute": "Federal Medicaid / IDPH Nursing Home Protocol",
                "timing": "Required prior to Skilled Nursing / Memory Care admission at " + home["short_name"],
            },
        )
    else:
        admission_day_gates.insert(
            0,
            {
                "title": "Independent Living (Domiciliary) Self-Care & ADL Verification",
                "statute": "20 ILCS 2805/2.01(d) • Anna/Quincy Domiciliary Standard",
                "timing": "Confirms ability to manage daily self-care independently without 24/7 skilled nursing",
            },
        )

    verified_cnt = sum(1 for it in req_items if it["required"] and it["verified"])
    total_req = sum(1 for it in req_items if it["required"])
    missing_labels = [it["title"] for it in req_items if it["required"] and not it["verified"]]

    return {
        "home_id": home["id"],
        "home_name": home["full_name"],
        "home_short_name": home["short_name"],
        "adjutant_address": home["street_address"],
        "adjutant_phone": home["admissions_phone"],
        "adjutant_fax": home.get("admissions_fax", ""),
        "care_level_code": care,
        "care_level_label": CARE_LEVEL_LABELS[care],
        "applicant_type": app_type,
        "applicant_label": APPLICANT_LABELS[app_type],
        "statutory_standard": statutory_standard,
        "state_and_va_forms": state_and_va_forms,
        "required_documents": req_items,
        "admission_day_gates": admission_day_gates,
        "verified_count": verified_cnt,
        "required_count": total_req,
        "missing_labels": missing_labels,
        "completeness_ready": verified_cnt >= total_req,
        "move_in_reminder": "Bring 10-day supply of medications in original containers + 10 days of labeled clothing + personal DME (walker/glasses/hearing aids).",
    }


def build_unified_upload_slots(
    *,
    selected_homes: list[str],
    applicant_type: str = "veteran",
    care_level: str = "skilled_nursing",
    uploaded_media: list[dict[str, Any]] | None = None,
    req_docs: dict[str, Any] | None = None,
    signals: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Build the deduplicated master upload checklist across all selected Illinois Veterans' Homes."""
    homes = selected_homes or ["quincy"]
    any_nursing = care_level in ("skilled_nursing", "memory_care") or any(
        h not in ("quincy", "anna") for h in homes
    )
    media = list(uploaded_media or [])
    rdocs = dict(req_docs or {})
    sigs = dict(signals or {})

    hp_file = _find_uploaded_for_slot(media, ("hp_90d",))
    imm_file = _find_uploaded_for_slot(media, ("immunizations_tb",))
    tb_in_hp = bool(
        hp_file
        and (
            "tb" in str(hp_file.get("meta") or "").lower()
            or "vaccin" in str(hp_file.get("meta") or "").lower()
            or "vaccinations" in (hp_file.get("fields_updated") or [])
        )
    )
    dd214_file = _find_uploaded_for_slot(media, ("dd214",))
    poa_file = _find_uploaded_for_slot(media, ("poa_directives", "polst"))
    fin_file = _find_uploaded_for_slot(media, ("financial_insurance", "va_benefits"))
    dep_file = _find_uploaded_for_slot(media, ("dependent_proof",))

    slots: list[dict[str, Any]] = [
        {
            "slot_key": "dd214",
            "title": "DD Form 214 (Honorable Discharge / Report of Separation)",
            "statute": "20 ILCS 2805/2.01 • Required at all 5 homes",
            "required": True,
            "uploaded_file": dd214_file,
            "verified": bool(dd214_file or rdocs.get("dd214")),
            "included_in_hp": False,
        },
        {
            "slot_key": "hp_90d",
            "title": (
                "History & Physical (< 60d) + 90-Day SNF Notes, Care Plan & MDS"
                if any_nursing
                else "History & Physical (< 60d) / Provider Clinical Evaluation"
            ),
            "statute": (
                "IL 497-0462 • 77 Ill. Adm. Code § 340.1310"
                if any_nursing
                else "IL 497-0462 • 20 ILCS 2805/2.01(d) (Domiciliary / Independent Living)"
            ),
            "required": True,
            "uploaded_file": hp_file,
            "verified": bool(hp_file or rdocs.get("hp_90d")),
            "included_in_hp": False,
        },
        {
            "slot_key": "immunizations_tb",
            "title": "Immunization & 2-Step TB / Mantoux Screening Records",
            "statute": "210 ILCS 45/2-213 • 77 Ill. Adm. Code § 340.1500(b)",
            "required": True,
            "uploaded_file": imm_file,
            "verified": bool(imm_file or tb_in_hp or rdocs.get("immunizations_tb")),
            "included_in_hp": bool(not imm_file and tb_in_hp),
        },
        {
            "slot_key": "financial_insurance",
            "title": "Financial & Insurance Package (VA Rating Letter, Medicare A/B, Income / 5-Yr Check)",
            "statute": "95 Ill. Adm. Code Part 108 (§ 108.60) • 38 CFR § 51.41",
            "required": True,
            "uploaded_file": fin_file,
            "verified": bool(
                fin_file
                or rdocs.get("financial_insurance")
                or (sigs.get("medicare_ab_verified") and int(sigs.get("va_rating_pct") or 0) > 0)
            ),
            "included_in_hp": False,
        },
        {
            "slot_key": "poa_directives",
            "title": "Healthcare & Property POA, Guardianship, Living Will / POLST",
            "statute": "755 ILCS 45 • 755 ILCS 35 • Required at all 5 homes",
            "required": True,
            "uploaded_file": poa_file,
            "verified": bool(poa_file or rdocs.get("poa_directives")),
            "included_in_hp": False,
        },
    ]

    if applicant_type == "spouse":
        slots.append(
            {
                "slot_key": "dependent_proof",
                "title": "Certified Marriage Certificate (≥ 5 Years) / Veteran Death Certificate",
                "statute": "20 ILCS 2805/2.02, 2.05 • Required for Spouses/Widow(er)s at Quincy & Anna",
                "required": True,
                "uploaded_file": dep_file,
                "verified": bool(dep_file or rdocs.get("dependent_proof")),
                "included_in_hp": False,
            }
        )
    elif applicant_type == "gold_star_parent":
        slots.append(
            {
                "slot_key": "dependent_proof",
                "title": "USDVA Gold Star Family Eligibility Determination Letter",
                "statute": "20 ILCS 2805/2.02a • Required for Gold Star Family at all 5 homes",
                "required": True,
                "uploaded_file": dep_file,
                "verified": bool(dep_file or rdocs.get("dependent_proof")),
                "included_in_hp": False,
            }
        )

    return slots
