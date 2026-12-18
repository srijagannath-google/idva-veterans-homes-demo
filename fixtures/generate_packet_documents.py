"""Generate structured sample admission & clinical packet PDFs for the IDVA portal.

Produces 9 clean, well-formatted test packet PDFs under app/static/docs/ matching
the portal's demonstration applicants (Hector R. Navarro and George T. Sullivan):
  1. DD-214_Honorable_Discharge.pdf
  2. Recent_HP_and_90Day_Progress_Notes.pdf
  3. Healthcare_Financial_POA_LivingWill.pdf
  4. VA_Benefits_Rating_and_Medicare_Verification.pdf
  5. IDVA_2026_Admission_Application_IL497-0290.pdf
  6. Illinois_POLST_Advance_Directive.pdf
  7. Sullivan_DD214_USN_Korea.pdf
  8. Sullivan_HP_90Day_Notes.pdf
  9. Sullivan_POA_Directives.pdf

All records use fictional test data (555 phone numbers, masked/test-range identifiers)
and are formatted as structured portal test packet summaries.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "app" / "static" / "docs"

NAVY = colors.HexColor("#003E62")
CIVIC_BLUE = colors.HexColor("#005180")
CRIMSON = colors.HexColor("#C3371E")
LIGHT_BG = colors.HexColor("#EEF3F8")
BORDER = colors.HexColor("#CBD6E2")
INK = colors.HexColor("#102130")
MUTED = colors.HexColor("#425568")
ROSE_BG = colors.HexColor("#FDF2F4")
ROSE_BORDER = colors.HexColor("#C86D82")
SUCCESS_BG = colors.HexColor("#DCFCE7")
SUCCESS_INK = colors.HexColor("#166534")
WARN_BG = colors.HexColor("#FEF3C7")
WARN_INK = colors.HexColor("#92400E")


def _draw_chrome(
    c: canvas.Canvas,
    doc_title: str,
    doc_subtitle: str,
    doc_code: str,
    page_num: int,
    total_pages: int,
    accent_color: colors.Color = CRIMSON,
) -> float:
    """Draw clean IDVA portal document header and footer; return starting Y coordinate."""
    w, h = letter
    # Top navy band
    c.setFillColor(NAVY)
    c.rect(0, h - 0.78 * inch, w, 0.78 * inch, fill=1, stroke=0)
    # Crimson accent bar under header
    c.setFillColor(accent_color)
    c.rect(0, h - 0.84 * inch, w, 0.06 * inch, fill=1, stroke=0)

    c.setFillColor(colors.white)
    title_size = 11.2 if len(doc_title) > 54 else (12.0 if len(doc_title) > 44 else 13.0)
    c.setFont("Helvetica-Bold", title_size)
    c.drawString(0.6 * inch, h - 0.36 * inch, doc_title)
    c.setFont("Helvetica", 8.8)
    c.drawString(0.6 * inch, h - 0.58 * inch, doc_subtitle)

    c.setFont("Courier-Bold", 8.5)
    c.drawRightString(w - 0.6 * inch, h - 0.36 * inch, doc_code)
    c.setFont("Helvetica", 8.0)
    c.drawRightString(w - 0.6 * inch, h - 0.58 * inch, f"Page {page_num} of {total_pages}")

    # Footer
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.6)
    c.line(0.6 * inch, 0.62 * inch, w - 0.6 * inch, 0.62 * inch)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7.8)
    c.drawString(
        0.6 * inch,
        0.44 * inch,
        "Illinois Veterans' Homes Admissions Portal • Sample Test Packet Record (Non-Operational Training Fixture)",
    )
    c.drawRightString(w - 0.6 * inch, 0.44 * inch, f"{doc_code} • Page {page_num}/{total_pages}")
    c.setFillColor(INK)
    return h - 1.12 * inch


def _draw_section_heading(c: canvas.Canvas, y: float, title: str) -> float:
    w, _ = letter
    c.setFillColor(CIVIC_BLUE)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(0.6 * inch, y, title.upper())
    c.setStrokeColor(CIVIC_BLUE)
    c.setLineWidth(1.0)
    c.line(0.6 * inch, y - 4, w - 0.6 * inch, y - 4)
    c.setFillColor(INK)
    return y - 18


def _draw_kv_grid(
    c: canvas.Canvas,
    y: float,
    rows: list[tuple[tuple[str, str], tuple[str, str]]],
    row_h: float = 34,
) -> float:
    """Draw a clean 2-column form box grid."""
    x_left = 0.6 * inch
    total_w = 7.3 * inch
    col_w = total_w / 2.0
    for (k1, v1), (k2, v2) in rows:
        y_bottom = y - row_h
        c.setStrokeColor(BORDER)
        c.setLineWidth(0.6)
        c.setFillColor(colors.white)
        c.rect(x_left, y_bottom, col_w, row_h, fill=1, stroke=1)
        c.rect(x_left + col_w, y_bottom, col_w, row_h, fill=1, stroke=1)

        c.setFillColor(MUTED)
        c.setFont("Helvetica-Bold", 7.3)
        c.drawString(x_left + 7, y - 11, k1.upper())
        c.drawString(x_left + col_w + 7, y - 11, k2.upper())

        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 9.4)
        c.drawString(x_left + 7, y - 25, v1[:54])
        c.drawString(x_left + col_w + 7, y - 25, v2[:54])
        y = y_bottom
    return y - 14


def _draw_wrapped_lines(
    c: canvas.Canvas,
    x: float,
    y: float,
    text: str,
    max_chars: int = 96,
    font: str = "Helvetica",
    size: float = 9.5,
    leading: float = 13.5,
    color: colors.Color = INK,
) -> float:
    c.setFont(font, size)
    c.setFillColor(color)
    words = text.split()
    line = ""
    for word in words:
        cand = f"{line} {word}".strip()
        if len(cand) > max_chars and line:
            c.drawString(x, y, line)
            y -= leading
            line = word
        else:
            line = cand
    if line:
        c.drawString(x, y, line)
        y -= leading
    return y


def _draw_table(
    c: canvas.Canvas,
    y: float,
    headers: list[tuple[str, float]],
    rows: list[list[str]],
    row_h: float = 22,
) -> float:
    x0 = 0.6 * inch
    total_w = sum(w for _, w in headers)
    # Header row
    c.setFillColor(LIGHT_BG)
    c.setStrokeColor(CIVIC_BLUE)
    c.setLineWidth(0.8)
    c.rect(x0, y - row_h, total_w, row_h, fill=1, stroke=1)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 8.5)
    cx = x0
    for label, col_w in headers:
        c.drawString(cx + 6, y - row_h + 7, label)
        cx += col_w
    y -= row_h

    c.setStrokeColor(BORDER)
    c.setLineWidth(0.5)
    for idx, row in enumerate(rows):
        c.setFillColor(colors.HexColor("#F8FAFC") if idx % 2 == 1 else colors.white)
        c.rect(x0, y - row_h, total_w, row_h, fill=1, stroke=1)
        c.setFillColor(INK)
        c.setFont("Helvetica", 8.5)
        cx = x0
        for val, (_, col_w) in zip(row, headers):
            c.drawString(cx + 6, y - row_h + 7, str(val)[:56])
            cx += col_w
        y -= row_h
    return y - 12


def _draw_callout_box(
    c: canvas.Canvas,
    y: float,
    title: str,
    body: str,
    bg: colors.Color = LIGHT_BG,
    border: colors.Color = CIVIC_BLUE,
    title_color: colors.Color = NAVY,
    height: float = 48,
) -> float:
    x0 = 0.6 * inch
    w = 7.3 * inch
    c.setFillColor(bg)
    c.setStrokeColor(border)
    c.setLineWidth(1.0)
    c.rect(x0, y - height, w, height, fill=1, stroke=1)
    c.setFillColor(title_color)
    c.setFont("Helvetica-Bold", 9.2)
    c.drawString(x0 + 10, y - 16, title)
    _draw_wrapped_lines(c, x0 + 10, y - 30, body, max_chars=95, size=8.7, leading=12, color=INK)
    return y - height - 14


def _build_dd214_summary(
    path: Path,
    *,
    veteran_name: str,
    dob: str,
    masked_id: str,
    branch: str,
    grade: str,
    specialty: str,
    entry_date: str,
    sep_date: str,
    net_service: str,
    foreign_service: str,
    conflict_era: str,
    decorations: str,
    character: str,
    sep_reason: str,
    home_of_record: str,
    doc_code: str,
) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    y = _draw_chrome(
        c,
        "MILITARY SERVICE & DISCHARGE VERIFICATION (DD-214 SUMMARY)",
        "IDVA Admissions Eligibility Record • Active Duty & Wartime Service Verification (20 ILCS 2805)",
        doc_code,
        1,
        1,
    )

    y = _draw_callout_box(
        c,
        y,
        "CHARACTER OF SERVICE VERIFIED: HONORABLE DISCHARGE (ELIGIBLE UNDER 20 ILCS 2805)",
        f"Active duty period ({entry_date} to {sep_date}) satisfies Illinois Veterans' Homes minimum active service requirement and {conflict_era} statutory priority tier.",
        bg=SUCCESS_BG,
        border=SUCCESS_INK,
        title_color=SUCCESS_INK,
        height=46,
    )

    y = _draw_section_heading(c, y, "1. Veteran Identification & Branch of Service")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Block 1 • Name (Last, First, Middle)", veteran_name), ("Block 2 • Department, Component & Branch", branch)),
            (("Block 3 • Test Service Record ID", masked_id), ("Date of Birth", dob)),
            (("Block 4a/b • Grade, Rate or Rank", grade), ("Block 11 • Primary Specialty (MOS / Rating)", specialty)),
            (("Block 7b • Home of Record at Entry", home_of_record), ("Service Era / Priority Classification", conflict_era)),
        ],
    )

    y = _draw_section_heading(c, y, "2. Record of Active Duty Service (Blocks 12a–12f)")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Block 12a • Date Entered Active Duty", entry_date), ("Block 12b • Separation Date This Period", sep_date)),
            (("Block 12c • Net Active Service This Period", net_service), ("Block 12f • Foreign / Sea Service", foreign_service)),
            (("Active Duty Training Only (ACDUTRA)?", "No — Full Active Federal Military Service"), ("Illinois Residency Verification", "Confirmed ≥ 12 Continuous Months")),
        ],
    )

    y = _draw_section_heading(c, y, "3. Decorations, Medals, Badges & Citations (Block 13)")
    y = _draw_callout_box(
        c,
        y,
        "Verified Campaign & Service Awards",
        decorations,
        bg=LIGHT_BG,
        border=BORDER,
        title_color=NAVY,
        height=54,
    )

    y = _draw_section_heading(c, y, "4. Separation Information (Blocks 23–28)")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Block 23 • Type of Separation", "Release from Active Duty / Honorable Discharge"), ("Block 24 • Character of Service", character)),
            (("Block 28 • Narrative Reason for Separation", sep_reason), ("Block 27 • Reentry / Discharge Standing", "Eligible — Good Standing")),
        ],
    )

    y = _draw_section_heading(c, y, "5. Admissions Office Verification Attestation")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Verified By (Sample Test Record)", "Office of the Adjutant — IDVA Admissions Intake"), ("Verification Date", "2027-01-13")),
            (("Packet Document Category", "DD-214 Honorable Discharge (Required)"), ("Completeness Gate Status", "PASS — Active Duty & Honorable Confirmed")),
        ],
    )
    c.showPage()
    c.save()


def _build_hp_90day_notes(
    path: Path,
    *,
    veteran_name: str,
    dob_age: str,
    county: str,
    allergies: str,
    diagnoses: str,
    vitals_row: list[tuple[tuple[str, str], tuple[str, str]]],
    mobility_diet: str,
    meds: list[list[str]],
    notes_90d: list[tuple[str, str, str]],
    physician: str,
    doc_code: str,
    fall_note: str,
) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)

    # PAGE 1: History & Physical (H&P)
    y = _draw_chrome(
        c,
        "PHYSICIAN HISTORY & PHYSICAL (H&P) — SKILLED NURSING ADMISSION",
        "IDVA Required Clinical Packet • Completed Within 30 Days of Transfer (IL 497-0462 Attachment)",
        doc_code,
        1,
        3,
    )
    y = _draw_callout_box(
        c,
        y,
        f"CRITICAL ALLERGIES & SAFETY PRECAUTIONS: {allergies}",
        f"{mobility_diet} • {fall_note}",
        bg=WARN_BG,
        border=WARN_INK,
        title_color=WARN_INK,
        height=46,
    )
    y = _draw_section_heading(c, y, "1. Patient Demographics & Admission Care Level")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Patient Name", veteran_name), ("DOB / Age", dob_age)),
            (("County of Residence", county), ("Requested Care Level", "Skilled Nursing Care (24/7 RN/CNA)")),
            (("Primary Active Diagnoses", diagnoses), ("Evaluating Physician", physician)),
        ],
    )
    y = _draw_section_heading(c, y, "2. Baseline Physical Examination & Vital Signs")
    y = _draw_kv_grid(c, y, vitals_row)

    y = _draw_section_heading(c, y, "3. Clinical Systems Summary & Medical Necessity")
    systems = [
        ("Cardiovascular / Respiratory", "Regular rate and rhythm; mild bibasilar rales improved on oral diuretic therapy; lungs clear to auscultation at baseline on room air."),
        ("Neurologic & Cognitive", "Alert and oriented; follows multi-step directions; communicates care preferences clearly with family support. No wandering or elopement history."),
        ("Musculoskeletal & Functional ADLs", f"{mobility_diet}. Requires 1-person stand-by/contact-guard assist for transfers, dressing, and bathing. Continent of bowel and bladder."),
        ("Skilled Nursing Certification", "Patient requires 24-hour licensed nursing observation, medication administration & cardiovascular monitoring, and rehabilitative physical therapy consistent with Illinois Veterans' Home Skilled Nursing placement."),
    ]
    for label, text in systems:
        c.setFont("Helvetica-Bold", 9.2)
        c.setFillColor(NAVY)
        c.drawString(0.6 * inch, y, f"{label}:")
        y = _draw_wrapped_lines(c, 0.72 * inch, y - 13, text, max_chars=96, size=8.9, leading=12.5)
        y -= 6

    y = _draw_kv_grid(
        c,
        y - 4,
        [
            (("Certifying Physician (Sample Record)", physician), ("H&P Exam Date", "2027-01-09")),
        ],
        row_h=30,
    )
    c.showPage()

    # PAGE 2: 90-Day Interdisciplinary Progress Notes & Active MAR
    y = _draw_chrome(
        c,
        "90-DAY INTERDISCIPLINARY PROGRESS NOTES & ACTIVE MEDICATION LIST",
        f"Patient: {veteran_name} ({dob_age}) • Reviewing Period: Past 90 Calendar Days",
        doc_code,
        2,
        3,
    )
    y = _draw_section_heading(c, y, "1. Active Physician Medication Orders (Reconciled MAR)")
    y = _draw_table(
        c,
        y,
        [
            ("Medication", 1.85 * inch),
            ("Dose & Route", 1.25 * inch),
            ("Frequency", 1.05 * inch),
            ("Indication & Nursing Parameters", 3.15 * inch),
        ],
        meds,
        row_h=22,
    )

    y = _draw_section_heading(c, y, "2. Chronological 90-Day Clinical & Rehabilitation Progress Notes")
    for date_lbl, discipline, note_text in notes_90d:
        c.setFillColor(LIGHT_BG)
        c.setStrokeColor(BORDER)
        c.rect(0.6 * inch, y - 18, 7.3 * inch, 18, fill=1, stroke=1)
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 8.8)
        c.drawString(0.68 * inch, y - 13, f"{date_lbl}  •  {discipline}")
        y -= 28
        y = _draw_wrapped_lines(c, 0.68 * inch, y, note_text, max_chars=96, size=8.8, leading=12.5)
        y -= 10
    c.showPage()

    # PAGE 3: Immunizations, TB/Mantoux & Infectious Disease Clearance
    y = _draw_chrome(
        c,
        "IMMUNIZATION, TB/MANTOUX & INFECTIOUS DISEASE SCREENING",
        f"Patient: {veteran_name} • Statutory Nursing Home Screening (210 ILCS 45/2-213)",
        doc_code,
        3,
        3,
    )
    y = _draw_callout_box(
        c,
        y,
        "INFECTIOUS DISEASE & TUBERCULOSIS CLEARANCE: NEGATIVE / CURRENT",
        "2-Step Mantoux TB skin test negative; chest radiograph negative for active pulmonary tuberculosis; MDRO/VRE/ESBL/C-Diff screen negative.",
        bg=SUCCESS_BG,
        border=SUCCESS_INK,
        title_color=SUCCESS_INK,
        height=44,
    )
    y = _draw_section_heading(c, y, "1. Tuberculosis (TB) Screening Record")
    y = _draw_table(
        c,
        y,
        [
            ("Screening Step", 1.8 * inch),
            ("Date Administered / Read", 1.75 * inch),
            ("Measurement / Result", 1.65 * inch),
            ("Clinician Review", 2.1 * inch),
        ],
        [
            ["Mantoux PPD — Step 1", "2026-12-18 / 2026-12-20", "0 mm induration (Negative)", "Cleared — RN Infection Control"],
            ["Mantoux PPD — Step 2", "2027-01-02 / 2027-01-04", "0 mm induration (Negative)", "Cleared — RN Infection Control"],
            ["PA/Lateral Chest X-Ray", "2027-01-05", "No active pulmonary infiltrate", "Verified — Radiology Summary"],
        ],
    )
    y = _draw_section_heading(c, y, "2. Vaccination Record (210 ILCS 45/2-213 Compliance)")
    y = _draw_table(
        c,
        y,
        [
            ("Vaccine", 2.1 * inch),
            ("Date Administered", 1.35 * inch),
            ("Status", 1.25 * inch),
            ("Clinical Notes", 2.6 * inch),
        ],
        [
            ["Influenza (High-Dose Senior)", "2026-10-14", "Current", "2026–2027 seasonal formulation"],
            ["Pneumococcal (PCV20 / Pneumovax)", "2025-11-08", "Current", "Satisfies 210 ILCS 45/2-213"],
            ["COVID-19 Updated Formulation", "2026-10-14", "Current", "Co-administered; tolerated well"],
            ["Tdap Booster", "2022-05-19", "Current", "Valid through 2032"],
        ],
    )
    y = _draw_section_heading(c, y, "3. PASRR Level I & Multi-Drug Resistant Organism (MDRO) Screen")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("PASRR Level I Screening", "Negative — No Serious Mental Illness / IDD Block"), ("MDRO / VRE / ESBL / C-Diff", "Negative — No Contact Isolation Required")),
            (("Behavioral & Elopement Screen", "Low Risk — Safe for Skilled Nursing Placement"), ("Medical Clearance Status", "Ready for Admissions Review Committee (ARC)")),
        ],
    )
    c.showPage()
    c.save()


def _build_poa_directives(
    path: Path,
    *,
    principal_name: str,
    principal_address: str,
    agent_name: str,
    agent_relation: str,
    agent_phone: str,
    successor_name: str,
    code_status: str,
    doc_code: str,
) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)

    # PAGE 1: Healthcare & Property POA Summary
    y = _draw_chrome(
        c,
        "HEALTHCARE & FINANCIAL POWER OF ATTORNEY SUMMARY",
        "Illinois Statutory Power of Attorney Summary (755 ILCS 45) • IDVA Legal Representative Record",
        doc_code,
        1,
        2,
    )
    y = _draw_section_heading(c, y, "1. Principal & Designated Legal Representative (Agent)")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Principal (Veteran Applicant)", principal_name), ("Principal Illinois Address", principal_address)),
            (("Primary Agent (Health Care & Property)", f"{agent_name} ({agent_relation})"), ("Agent Telephone (Test Line)", agent_phone)),
            (("Successor Agent", successor_name), ("Effective Scope", "Health Care Decisions & Financial / Benefits")),
        ],
    )
    y = _draw_section_heading(c, y, "2. Enumerated Admissions, Clinical & Financial Authorities")
    clauses = [
        "1. Long-Term Care Placement: Authorized to execute admission applications, residency contracts, and multi-home waitlist documents for Illinois Veterans' Homes.",
        "2. HIPAA & Medical Records Access: Authorized as Personal Representative under 45 CFR § 164.502(g) to inspect, receive, and disclose hospital H&P records, medication orders, and care conference plans.",
        "3. Clinical Consent & Care Planning: Authorized to participate in care conferences, consent to routine/skilled nursing treatments, and coordinate transitions with attending physicians.",
        "4. VA Benefits & Maintenance Fee Coordination: Authorized to coordinate VA service-connected compensation, Medicare Part A & B coverage, and IDVA monthly maintenance fee worksheets under 20 ILCS 2805 and 38 CFR § 51.41.",
    ]
    for clause in clauses:
        y = _draw_wrapped_lines(c, 0.65 * inch, y, clause, max_chars=96, size=9.1, leading=13)
        y -= 6

    y = _draw_section_heading(c, y - 4, "3. Execution & Witness Verification Record")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Principal Execution", f"On File — {principal_name} (Signed 2025-08-14)"), ("Agent Acceptance", f"On File — {agent_name} ({agent_relation})")),
            (("Witnesses", "Two Independent Adult Witnesses Recorded"), ("Document Status", "Active & Unrevoked — Verified for Admission")),
        ],
    )
    c.showPage()

    # PAGE 2: Living Will & Advance Care Directives Summary
    y = _draw_chrome(
        c,
        "LIVING WILL DECLARATION & ADVANCE CARE DIRECTIVES",
        f"Principal: {principal_name} • Illinois Living Will Act Summary (755 ILCS 35)",
        doc_code,
        2,
        2,
    )
    y = _draw_callout_box(
        c,
        y,
        f"DOCUMENTED CODE STATUS & CARE PREFERENCE: {code_status}",
        "Advance directive preferences reviewed with principal and healthcare agent. Facility nursing team must verify original POLST checkbox prior to floor admission.",
        bg=LIGHT_BG,
        border=CIVIC_BLUE,
        title_color=NAVY,
        height=46,
    )
    y = _draw_section_heading(c, y, "1. Living Will & Comfort Care Preferences")
    prefs = [
        ("End-of-Life Preferences", "Prioritize pain relief, dignity, family presence, and clear bilingual communication with designated Healthcare Power of Attorney prior to major escalations."),
        ("Hospital Transfer Guidance", "Coordinate with attending physician and Healthcare Agent for acute medical events requiring diagnostic imaging or inpatient stabilization."),
        ("Spiritual & Personal Dignity Notes", "Honor daily comfort routines, preferred name, hearing/vision accommodations, and family care conference participation."),
    ]
    for title, text in prefs:
        c.setFont("Helvetica-Bold", 9.2)
        c.setFillColor(NAVY)
        c.drawString(0.6 * inch, y, f"{title}:")
        y = _draw_wrapped_lines(c, 0.72 * inch, y - 13, text, max_chars=95, size=9.0, leading=13)
        y -= 8

    y = _draw_section_heading(c, y, "2. Packet Attachment Verification")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Healthcare POA Attached", "Yes — Active"), ("Financial / Property POA Attached", "Yes — Active")),
            (("Living Will Declaration", "Yes — Signed 2025-08-14"), ("Illinois POLST Status", "Separate Original Scan Included in Packet")),
        ],
    )
    c.showPage()
    c.save()


def _build_va_benefits_medicare(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    y = _draw_chrome(
        c,
        "VA DISABILITY RATING, MEDICARE & ILLINOIS RESIDENCY SUMMARY",
        "IDVA Maintenance Fee & Statutory Eligibility Verification (20 ILCS 2805 • 38 CFR § 51.41)",
        "PKT-NAV-BEN-2027",
        1,
        1,
    )
    y = _draw_section_heading(c, y, "1. U.S. Department of Veterans Affairs Benefit Summary")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Veteran Name", "NAVARRO, HECTOR R."), ("VA Claim Reference (Test ID)", "VA-FILE-900-0194")),
            (("Combined Service-Connected Rating", "40% (Increase Review Pending)"), ("Monthly VA Compensation", "$774.16 / month (Tax-Exempt)")),
            (("38 CFR § 51.41 70%+ Fee Exemption", "Not Yet Triggered (Auto-Monitored if ≥70%)"), ("VA Aid & Attendance / Pension", "Not Currently Receiving")),
        ],
    )
    y = _draw_table(
        c,
        y,
        [
            ("Service-Connected Condition", 3.1 * inch),
            ("Assigned Rating", 1.3 * inch),
            ("Effective Date", 1.3 * inch),
            ("Review Status", 1.6 * inch),
        ],
        [
            ["Ischemic Heart Disease (Vietnam Presumptive)", "20%", "2019-03-01", "Active — Increase Claim"],
            ["Left Knee Degenerative Joint Disease", "20%", "2016-07-15", "Static / Active"],
            ["Bilateral Tinnitus", "10%", "2016-07-15", "Static / Active"],
        ],
    )

    y = _draw_section_heading(c, y, "2. Medicare Part A & Part B Coverage Verification")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Medicare Part A (Hospital Insurance)", "Active — Effective 2013-06-01"), ("Medicare Part B (Medical Insurance)", "Active — Effective 2013-06-01")),
            (("Medicare Part D / VA Pharmacy", "VA Consolidated Mail Outpatient Pharmacy"), ("Supplemental Coverage", "Medicare Supplement Plan G Active")),
        ],
    )

    y = _draw_section_heading(c, y, "3. Illinois Continuous Residency & 5-Year Asset Affidavit")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Illinois County of Residence", "Adams County, IL (Quincy)"), ("Continuous Illinois Residency", "24 Years (Exceeds 12-Month Statutory Minimum)")),
            (("5-Year Asset Lookback Declaration", "No Disqualifying Transfers Reported"), ("Estimated IDVA Monthly Fee Tier", "Standard Income-Adjusted Tier (Cap Applies)")),
        ],
    )
    c.showPage()
    c.save()


def _build_idva_2026_application(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)

    # PAGE 1: Multi-Home Admission Application Summary (IL 497-0290)
    y = _draw_chrome(
        c,
        "IDVA 2026 APPLICATION FOR ADMISSION (IL 497-0290 SUMMARY)",
        "Unified Multi-Home Admission Package • Dispatched to Selected Illinois Veterans' Homes",
        "IL-497-0290-NAV",
        1,
        2,
    )
    y = _draw_callout_box(
        c,
        y,
        "MULTI-HOME SELECTION (3 ILLINOIS VETERANS' HOMES SELECTED — ONE UNIFIED INTAKE)",
        "[X] Quincy Veterans' Home (Primary)  •  [X] LaSalle Veterans' Home  •  [X] Manteno Veterans' Home  (Chicago & Anna: Not Selected)",
        bg=LIGHT_BG,
        border=CIVIC_BLUE,
        title_color=NAVY,
        height=50,
    )
    y = _draw_section_heading(c, y, "Section A • Applicant Identity, Military Service & Residency")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Applicant Full Name", "NAVARRO, HECTOR R."), ("Applicant Category", "Honorably Discharged Illinois Veteran")),
            (("Date of Birth / Age", "06/14/1948 (Age 78)"), ("Preferred Language", "Español / English (Bilingual Family)")),
            (("Military Branch & Era", "U.S. Army • Vietnam Era (1968–1971)"), ("Discharge Character", "Honorable (DD-214 Attached)")),
            (("Illinois Continuous Residency", "Confirmed — Adams County (24 Years)"), ("Care Level Requested", "Skilled Nursing Care")),
        ],
    )
    y = _draw_section_heading(c, y, "Section B • Representative, Benefits & Legal Directives")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Emergency Contact / POA", "Elena Navarro (Daughter) • (217) 555-0194"), ("Advance Directives", "Healthcare & Financial POA + Living Will")),
            (("Medicare Coverage", "Medicare Part A & Part B Active"), ("VA Disability Rating", "40% Service-Connected (Review Pending)")),
            (("Current Location", "VA Illini Medical Center (Hospital Transfer)"), ("Waitlist Priority Tier", "Tier 1 — Wartime Illinois Veteran")),
        ],
    )
    y = _draw_section_heading(c, y, "Section C • Required Packet Attachments Checklist")
    y = _draw_table(
        c,
        y,
        [
            ("Required Document", 2.8 * inch),
            ("Attached Filename", 2.9 * inch),
            ("Status", 1.6 * inch),
        ],
        [
            ["DD-214 Honorable Discharge", "DD-214_Honorable_Discharge.pdf", "Attached & Verified"],
            ["Recent H&P + 90-Day Clinical Notes", "Recent_HP_and_90Day_Progress_Notes.pdf", "Attached & Verified"],
            ["Healthcare & Financial POA / Living Will", "Healthcare_Financial_POA_LivingWill.pdf", "Attached & Verified"],
            ["VA Rating & Medicare Part A/B Proof", "VA_Benefits_Rating_and_Medicare_Verification.pdf", "Attached & Verified"],
            ["Illinois POLST Advance Directive", "Illinois_POLST_Advance_Directive.pdf", "Attached (Scan)"],
        ],
    )
    c.showPage()

    # PAGE 2: Health Questionnaire Summary (IL 497-0462) & 4-Party Sign-Off
    y = _draw_chrome(
        c,
        "IDVA HEALTH QUESTIONNAIRE (IL 497-0462) & FACILITY SIGN-OFFS",
        "Applicant: NAVARRO, HECTOR R. • Clinical Screening & Admissions Review Committee (ARC)",
        "IL-497-0462-NAV",
        2,
        2,
    )
    y = _draw_section_heading(c, y, "1. Clinical & Functional Assessment Summary")
    y = _draw_kv_grid(
        c,
        y,
        [
            (("Primary Diagnoses", "Post-acute CHF, Type 2 DM, Mobility Rehab"), ("Known Drug Allergies", "Penicillin (Rash), Sulfa")),
            (("Mobility & DME Equipment", "Rolling Walker (1-Person Assist), Reading Glasses"), ("Diet & Swallowing", "Low-Sodium Cardiac • Regular Liquids / Whole Tabs")),
            (("Recent Falls (Past 90 Days)", "1 non-injury stumble 3 wks ago — Fall Precaution"), ("Vaccinations & TB", "TB Negative • Flu, COVID-19 & Pneumovax Current")),
            (("Behavioral / Wandering Screen", "No elopement or combative history"), ("Personal Dignity / Comfort", "Prefers 2 pillows at night & classical music")),
        ],
    )
    y = _draw_section_heading(c, y, "2. Statutory Facility Review & Four-Party Sign-Off Block")
    y = _draw_table(
        c,
        y,
        [
            ("Reviewing Authority", 2.2 * inch),
            ("Statutory Gate", 2.8 * inch),
            ("Status", 2.3 * inch),
        ],
        [
            ["Applicant / Legal Representative", "Application Attestation & Consent", "Signed — Elena Navarro (POA)"],
            ["Office of the Adjutant", "DD-214, IL Residency & 5-Yr Asset Gate", "Queued for Home Adjutant"],
            ["Medical Officer / ARC", "Skilled Nursing Level-of-Care & PASRR", "Queued for Facility ARC"],
            ["Facility Administrator", "Final Chronological Waitlist Approval", "Pending ARC Clearance"],
        ],
        row_h=26,
    )
    c.showPage()
    c.save()


def _build_polst_summary(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    y = _draw_chrome(
        c,
        "ILLINOIS POLST — PRACTITIONER ORDERS FOR LIFE-SUSTAINING TREATMENT",
        "Clinical Code Status Verification Record • Always Confirm Original Signed Form at Bedside",
        "POLST-NAV-2027",
        1,
        1,
        accent_color=ROSE_BORDER,
    )
    # Classic soft pink POLST form tint
    c.setFillColor(ROSE_BG)
    c.setStrokeColor(ROSE_BORDER)
    c.setLineWidth(1.2)
    c.rect(0.6 * inch, 1.0 * inch, 7.3 * inch, y - 0.9 * inch, fill=1, stroke=1)
    y -= 18

    c.setFillColor(colors.HexColor("#7F1D1D"))
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(0.8 * inch, y, "PATIENT: NAVARRO, HECTOR R.   •   DOB: 06/14/1948   •   HEALTHCARE POA: ELENA NAVARRO")
    y -= 24

    sections = [
        (
            "SECTION A — CARDIOPULMONARY RESUSCITATION (CPR)",
            "[ X ]  Attempt Resuscitation / CPR (Full Code)          [   ]  Do Not Attempt Resuscitation / DNR",
            "When patient has no pulse and is not breathing, initiate full emergency cardiopulmonary resuscitation.",
        ),
        (
            "SECTION B — MEDICAL INTERVENTIONS",
            "[ X ]  Full Treatment          [   ]  Selective Treatment          [   ]  Comfort-Focused Treatment",
            "Transfer to hospital if indicated; include ICU/cardiac stabilization when clinically appropriate.",
        ),
        (
            "SECTION C — MEDICALLY ADMINISTERED NUTRITION",
            "[ X ]  Trial period of medically administered nutrition          [   ]  Long-term          [   ]  No artificial nutrition",
            "Always offer food and fluids by mouth as clinically tolerated (Low-Sodium Cardiac, Whole Tablets OK).",
        ),
        (
            "SECTION D — SIGNATURES & CLINICAL REVIEW",
            "Patient / Legal Rep: Elena Navarro (Healthcare POA)   •   Practitioner: Dr. R. Holloway, MD",
            "Reviewed Date: 2027-01-09   •   Verify signed original POLST form upon arrival at receiving Veterans' Home.",
        ),
    ]
    for title, choice, note in sections:
        c.setFillColor(colors.white)
        c.setStrokeColor(ROSE_BORDER)
        c.setLineWidth(0.8)
        c.rect(0.8 * inch, y - 78, 6.9 * inch, 78, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#7F1D1D"))
        c.setFont("Helvetica-Bold", 9.5)
        c.drawString(0.95 * inch, y - 18, title)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 9.6)
        c.drawString(0.95 * inch, y - 38, choice)
        _draw_wrapped_lines(c, 0.95 * inch, y - 55, note, max_chars=90, size=8.5, leading=11.5, color=MUTED)
        y -= 92

    c.showPage()
    c.save()


def generate_all_packet_documents(out_dir: Path | None = None) -> list[Path]:
    """Generate all 9 structured sample IDVA admission & clinical packet PDFs."""
    target = out_dir or DOCS_DIR
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    # 1. Navarro DD-214
    p1 = target / "DD-214_Honorable_Discharge.pdf"
    _build_dd214_summary(
        p1,
        veteran_name="NAVARRO, HECTOR R.",
        dob="06/14/1948",
        masked_id="XXX-XX-0194 (Test Record)",
        branch="U.S. Army — Regular Army (RA)",
        grade="SGT / E-5",
        specialty="11B20 — Infantryman",
        entry_date="1968-06-12",
        sep_date="1971-06-11",
        net_service="03 Years, 00 Months, 00 Days",
        foreign_service="01 Year, 00 Months, 14 Days (Vietnam)",
        conflict_era="Vietnam Era — Tier 1 Wartime Priority",
        decorations="National Defense Service Medal • Vietnam Service Medal w/ 2 Bronze Service Stars • Republic of Vietnam Campaign Medal • Combat Infantryman Badge • Good Conduct Medal",
        character="HONORABLE",
        sep_reason="Completion of Required Active Service",
        home_of_record="Quincy, Adams County, Illinois",
        doc_code="DD214-NAV-2027",
    )
    written.append(p1)

    # 2. Navarro H&P + 90-Day Notes + Active MAR + TB/Vaccines
    p2 = target / "Recent_HP_and_90Day_Progress_Notes.pdf"
    _build_hp_90day_notes(
        p2,
        veteran_name="NAVARRO, HECTOR R.",
        dob_age="06/14/1948 (Age 78)",
        county="Adams County, Illinois",
        allergies="PENICILLIN (Rash), SULFA",
        diagnoses="Post-acute CHF, Type 2 DM, Mobility Rehab",
        vitals_row=[
            (("Blood Pressure", "128 / 76 mmHg (Sitting)"), ("Heart Rate / Rhythm", "72 bpm • Regular")),
            (("Oxygen Saturation (SpO2)", "97% on Room Air"), ("Temperature / Resp Rate", "98.2 °F • 16 / min")),
            (("Current Weight", "174.2 lbs (Stable ±0.8% / 30d)"), ("Code Status", "Full Code (POLST Attached)")),
        ],
        mobility_diet="Rolling Walker (1-Person Assist) • Low-Sodium Cardiac Diet • Whole Tablets OK",
        meds=[
            ["Lisinopril", "10 mg PO", "Daily", "CHF / Hypertension • Hold if SBP < 100"],
            ["Furosemide", "20 mg PO", "Daily AM", "Volume management • Daily weight watch"],
            ["Metformin", "500 mg PO", "BID w/ meals", "Type 2 Diabetes • Monitor renal function"],
            ["Aspirin", "81 mg PO", "Daily", "Cardiovascular prophylaxis"],
            ["Atorvastatin", "20 mg PO", "QHS", "Hyperlipidemia"],
        ],
        notes_90d=[
            ("2026-10-28 (Day -77)", "Primary Care Clinic (VA Illini)", "Stable outpatient follow-up for CHF and Type 2 DM. A1c 6.9%. No lower-extremity edema. Daughter Elena accompanied patient; discussed future Illinois Veterans' Home skilled nursing application."),
            ("2026-12-02 (Day -42)", "Cardiology Follow-Up", "Mild exertional dyspnea noted; oral Furosemide continued at 20 mg daily with good response. Low-sodium cardiac meal plan reinforced. Patient sleeps comfortably with two pillows."),
            ("2026-12-23 (Day -21)", "Urgent Care / Fall Evaluation", "Experienced one non-injury stumble at home turning toward kitchen hallway. Hip and wrist X-rays negative for fracture. Initiated rolling walker training and fall precaution plan."),
            ("2027-01-09 (Day -4)", "Physical Therapy & Discharge Planning", "Ambulated 65 feet with rolling walker and 1-person contact guard. Tolerates regular thin liquids and whole tablets cleanly. Cleared for Skilled Nursing transfer to Quincy, LaSalle, or Manteno Veterans' Home."),
        ],
        physician="Dr. R. Holloway, MD (Internal Medicine)",
        doc_code="HP90-NAV-2027",
        fall_note="1 non-injury stumble 3 weeks ago — active fall precaution.",
    )
    written.append(p2)

    # 3. Navarro Healthcare & Financial POA + Living Will
    p3 = target / "Healthcare_Financial_POA_LivingWill.pdf"
    _build_poa_directives(
        p3,
        principal_name="NAVARRO, HECTOR R.",
        principal_address="1420 Maine St., Quincy, IL 62301 (Adams County)",
        agent_name="Elena Navarro",
        agent_relation="Daughter",
        agent_phone="(217) 555-0194",
        successor_name="Miguel Navarro (Son) • (217) 555-0198",
        code_status="FULL CODE — Attempt CPR / Full Treatment (Verified with Agent)",
        doc_code="POA-NAV-2027",
    )
    written.append(p3)

    # 4. Navarro VA Benefits Rating & Medicare Verification
    p4 = target / "VA_Benefits_Rating_and_Medicare_Verification.pdf"
    _build_va_benefits_medicare(p4)
    written.append(p4)

    # 5. Navarro 2026 IDVA Admission Application (IL 497-0290 / IL 497-0462)
    p5 = target / "IDVA_2026_Admission_Application_IL497-0290.pdf"
    _build_idva_2026_application(p5)
    written.append(p5)

    # 6. Navarro Illinois POLST
    p6 = target / "Illinois_POLST_Advance_Directive.pdf"
    _build_polst_summary(p6)
    written.append(p6)

    # 7-9. Seeded Multi-Home Applicant: George T. Sullivan (PKT-QUINCY-2027-041)
    p7 = target / "Sullivan_DD214_USN_Korea.pdf"
    _build_dd214_summary(
        p7,
        veteran_name="SULLIVAN, GEORGE T.",
        dob="03/22/1933",
        masked_id="XXX-XX-0411 (Test Record)",
        branch="U.S. Navy — Active Duty (USN)",
        grade="PO2 / E-5 (Boatswain's Mate)",
        specialty="BM2 — Deck & Seamanship",
        entry_date="1951-07-09",
        sep_date="1955-07-08",
        net_service="04 Years, 00 Months, 00 Days",
        foreign_service="01 Year, 11 Months, 05 Days (Western Pacific)",
        conflict_era="Korean War Era — Tier 1 Wartime Priority",
        decorations="Korean Service Medal w/ 3 Bronze Stars • United Nations Service Medal • National Defense Service Medal • Navy Good Conduct Medal",
        character="HONORABLE",
        sep_reason="Expiration of Active Obligated Service",
        home_of_record="Springfield, Sangamon County, Illinois",
        doc_code="DD214-SUL-2027",
    )
    written.append(p7)

    p8 = target / "Sullivan_HP_90Day_Notes.pdf"
    _build_hp_90day_notes(
        p8,
        veteran_name="SULLIVAN, GEORGE T.",
        dob_age="03/22/1933 (Age 93)",
        county="Sangamon County, Illinois (48 yrs continuous)",
        allergies="NKDA (No Known Drug Allergies)",
        diagnoses="Hypertension, Osteoarthritis, Mild Bilateral Hearing Loss",
        vitals_row=[
            (("Blood Pressure", "134 / 74 mmHg (Sitting)"), ("Heart Rate / Rhythm", "68 bpm • Regular")),
            (("Oxygen Saturation (SpO2)", "96% on Room Air"), ("Temperature / Resp Rate", "98.0 °F • 16 / min")),
            (("Current Weight", "162.0 lbs (Stable)"), ("VA Rating / Fee", "80% SC ($0/mo • 38 CFR § 51.41)")),
        ],
        mobility_diet="Rolling Walker • Bilateral Hearing Aids • Regular Heart-Healthy Diet",
        meds=[
            ["Amlodipine", "5 mg PO", "Daily", "Hypertension • Monitor BP daily"],
            ["Acetaminophen", "500 mg PO", "Q8H PRN", "Osteoarthritis knee discomfort"],
            ["Vitamin D3", "1000 IU PO", "Daily", "Bone health & fall prevention"],
        ],
        notes_90d=[
            ("2026-11-10 (Day -64)", "VA Outpatient Geriatrics", "Oriented x3; pleasant and cooperative. Uses bilateral hearing aids effectively. Daughter Margaret coordinates appointments and IDVA multi-home waitlist."),
            ("2026-12-19 (Day -25)", "Physical Therapy Review", "Steady with rolling walker, 1-person assist for bathing and transfers. Zero falls in past 90 days."),
            ("2027-01-04 (Day -9)", "Pre-Admission ARC Summary", "All TB/Mantoux 2-step tests negative; Pneumovax and seasonal flu current. Approved for Skilled Nursing waitlist at Quincy, LaSalle, and Manteno."),
        ],
        physician="Dr. K. Lindholm, MD (Geriatrics)",
        doc_code="HP90-SUL-2027",
        fall_note="No falls reported in past 90 days.",
    )
    written.append(p8)

    p9 = target / "Sullivan_POA_Directives.pdf"
    _build_poa_directives(
        p9,
        principal_name="SULLIVAN, GEORGE T.",
        principal_address="2104 S. 6th St., Springfield, IL 62703 (Sangamon County)",
        agent_name="Margaret Sullivan",
        agent_relation="Daughter",
        agent_phone="(217) 555-0142",
        successor_name="Thomas Sullivan (Son) • (217) 555-0149",
        code_status="Selective Treatment — Verified with Healthcare POA (POLST on File)",
        doc_code="POA-SUL-2027",
    )
    written.append(p9)

    return written


if __name__ == "__main__":
    files = generate_all_packet_documents()
    for f in files:
        print(f"Generated {f.relative_to(REPO_ROOT)} ({f.stat().st_size:,} bytes)")
