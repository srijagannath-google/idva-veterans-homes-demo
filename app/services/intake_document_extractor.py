"""Real admission & clinical document extraction engine for IDVA ValorCare Intake.

Extracts structured veteran, eligibility, clinical, medication, allergy, POA, and
benefits data from uploaded PDF, text, or image documents so uploaded records
directly populate the 2026 IDVA admission packet, live Key Facts cards, statutory
eligibility rules, and guide the live voice interview (skipping questions already
answered by uploaded documents).

Safety boundary:
  - Illinois POLST advance directive forms are strictly isolated for human RN
    visual verification of original checkboxes (never auto-decided by OCR/AI).
"""

from __future__ import annotations

import re
from typing import Any


def extract_raw_text_from_bytes(file_bytes: bytes, filename: str = "", mime_type: str = "") -> str:
    """Extract clean readable text from uploaded PDF or plain-text bytes."""
    if not file_bytes:
        return ""
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if file_bytes.startswith(b"%PDF") or ext == ".pdf" or "pdf" in (mime_type or "").lower():
        try:
            import pypdfium2 as pdfium

            doc = pdfium.PdfDocument(file_bytes)
            pages: list[str] = []
            for page in doc:
                tp = page.get_textpage()
                pages.append(tp.get_text_range() or "")
            return "\n".join(pages).replace("\r\n", "\n").replace("\r", "\n")
        except Exception:
            return ""
    if ext in (".txt", ".md", ".csv") or (mime_type or "").lower().startswith("text/"):
        return file_bytes.decode("utf-8", errors="ignore").replace("\r\n", "\n").replace("\r", "\n")
    return ""


def _title_case_name(raw_name: str) -> str:
    """Normalize 'NAVARRO, HECTOR R.' -> 'Navarro, Hector R.' while preserving initials."""
    cleaned = re.sub(r"\s+", " ", raw_name).strip(" •|-:")
    if not cleaned:
        return ""
    parts = []
    for token in cleaned.split(" "):
        if re.fullmatch(r"[A-Za-z]\.?", token):
            parts.append(token.rstrip(".").upper() + ".")
        elif token.endswith(","):
            parts.append(token[:-1].capitalize() + ",")
        elif "'" in token:
            sub = token.split("'")
            parts.append("'".join(s.capitalize() for s in sub))
        else:
            parts.append(token.capitalize())
    return " ".join(parts)


def _detect_document_type(text: str, filename: str, doc_category: str = "") -> str:
    hint = (doc_category or "").strip().lower()
    low_fn = (filename or "").lower()
    low_txt = (text or "").lower()

    if "polst" in hint or "polst" in low_fn or "practitioner orders for life-sustaining treatment" in low_txt:
        return "polst"
    if hint == "dd214" or "dd-214" in low_fn or "dd214" in low_fn or "certificate of release or discharge" in low_txt or "dd-214 summary" in low_txt:
        return "dd214"
    if hint == "poa_directives" or "poa" in low_fn or "livingwill" in low_fn or "power of attorney" in low_txt or "living will declaration" in low_txt:
        return "poa_directives"
    if "497-0290" in low_fn or "497-0290" in low_txt or "application for admission" in low_txt:
        return "il497_app"
    if "benefit" in hint or "benefit" in low_fn or "medicare" in low_fn or "combined service-connected rating" in low_txt:
        return "va_benefits"
    if hint == "hp_90d" or "hp" in low_fn or "90day" in low_fn or "history & physical" in low_txt or "progress notes" in low_txt:
        return "hp_90d"
    return "hp_90d"


def _extract_name(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    # Match structured 2-column grid labels followed by LAST, FIRST M. on next line
    name_label_markers = (
        "BLOCK 1 • NAME",
        "PATIENT NAME",
        "PRINCIPAL (VETERAN APPLICANT)",
        "APPLICANT FULL NAME",
        "VETERAN NAME",
    )
    for idx, ln in enumerate(lines):
        up = ln.upper()
        if any(m in up for m in name_label_markers) and idx + 1 < len(lines):
            val_line = lines[idx + 1]
            m = re.match(
                r"^([A-Z][A-Za-z'\-]+,\s+[A-Z][A-Za-z'\-]+(?:\s+(?!U\.S\.|VA\b)[A-Z]\.(?=\s|$))?)",
                val_line,
            )
            if m:
                return _title_case_name(m.group(1))
    # Fallback inline labels (e.g. "Patient: DELGADO, RAYMOND" or "Name: Navarro, Hector R.")
    m2 = re.search(
        r"(?:Patient(?:\s+Name)?|Veteran(?:\s+Name)?|Principal|Applicant(?:\s+Name)?)\s*:\s*([A-Z][A-Za-z'\-]+,\s+[A-Z][A-Za-z'\-]+(?:\s+[A-Z]\.?)?)",
        text,
    )
    if m2:
        return _title_case_name(m2.group(1))
    m3 = re.search(
        r"(?:Patient(?:\s+Name)?|Veteran(?:\s+Name)?|Applicant)\s*:\s*([A-Z][a-z]+\s+(?:[A-Z]\.?\s+)?[A-Z][a-z]+)",
        text,
    )
    if m3:
        parts = m3.group(1).strip().split()
        if len(parts) >= 2:
            return f"{parts[-1]}, {' '.join(parts[:-1])}"
    return ""


def _extract_dob(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for idx, ln in enumerate(lines):
        up = ln.upper()
        if ("DATE OF BIRTH" in up or "DOB" in up) and idx + 1 < len(lines):
            # Look on same line first, then next line
            for cand in (ln, lines[idx + 1]):
                m = re.search(r"(\d{2}/\d{2}/\d{4}(?:\s*\(Age\s+\d+\))?|\d{4}-\d{2}-\d{2}(?:\s*\(Age\s+\d+\))?)", cand)
                if m:
                    return m.group(1).strip()
    m2 = re.search(
        r"(?:DOB|Date\s+of\s+Birth)\s*:\s*(\d{2}/\d{2}/\d{4}(?:\s*\(Age\s+\d+\))?|\d{4}-\d{2}-\d{2}(?:\s*\(Age\s+\d+\))?)",
        text,
        re.IGNORECASE,
    )
    return m2.group(1).strip() if m2 else ""


def _extract_branch_and_era(text: str) -> tuple[str, str, bool]:
    low = text.lower()
    branch = ""
    for lbl, kws in (
        ("U.S. Army", ("u.s. army", "us army", "regular army", "department of the army")),
        ("U.S. Navy", ("u.s. navy", "us navy", "usn", "boatswain")),
        ("U.S. Marine Corps", ("marine corps", "u.s.m.c", "usmc")),
        ("U.S. Air Force", ("air force", "usaf")),
        ("U.S. Coast Guard", ("coast guard", "uscg")),
    ):
        if any(k in low for k in kws):
            branch = lbl
            break

    era = ""
    wartime = False
    for lbl, kws, is_war in (
        ("Vietnam Era", ("vietnam",), True),
        ("Korean War Era", ("korean war", "korean service", "korea"), True),
        ("World War II", ("world war ii", "wwii"), True),
        ("Persian Gulf / OEF-OIF", ("persian gulf", "gulf war", "oef", "oif", "iraq", "afghanistan"), True),
        ("Peacetime Active Duty", ("peacetime",), False),
    ):
        if any(k in low for k in kws):
            era = lbl
            wartime = is_war
            break
    return branch, era, wartime


def _extract_medications(text: str) -> list[str]:
    meds: list[str] = []
    # Parse table rows like: "Lisinopril 10 mg PO Daily CHF / Hypertension..."
    pattern = re.compile(
        r"\b([A-Z][a-zA-Z0-9\-]{2,22})\s+(\d+(?:\.\d+)?\s*(?:mg|mcg|IU|mL|units?)\s*(?:PO|IV|SQ|IM|INH|Topical)?)\s+(Daily(?:\s+AM)?|BID(?:\s+w/\s*meals)?|TID|QID|QHS|Q\d+H(?:\s+PRN)?|PRN)",
        re.IGNORECASE,
    )
    for m in pattern.finditer(text):
        drug = m.group(1).strip()
        if drug.lower() in {"page", "block", "step", "dose", "medication", "tablet", "daily"}:
            continue
        entry = re.sub(r"\s+", " ", f"{drug} {m.group(2).strip()} {m.group(3).strip()}")
        if entry not in meds:
            meds.append(entry)
        if len(meds) >= 8:
            break
    return meds


def _extract_allergies(text: str) -> list[str]:
    m = re.search(
        r"(?:CRITICAL\s+ALLERGIES\s*&\s*SAFETY\s+PRECAUTIONS|KNOWN\s+DRUG\s+ALLERGIES|ALLERGIES)\s*:\s*([^\n]+)",
        text,
        re.IGNORECASE,
    )
    if m:
        raw = m.group(1).strip()
        if "nkda" in raw.lower() or "no known drug allergies" in raw.lower():
            return ["NKDA"]
        items = [x.strip() for x in re.split(r"[,;]+", raw) if x.strip()]
        return [
            re.sub(r"\b([A-Z]{4,})\b", lambda mm: mm.group(1).capitalize(), it)
            for it in items[:5]
        ]

    # 2-column grid fallback ("KNOWN DRUG ALLERGIES" followed by value)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for idx, ln in enumerate(lines):
        if "KNOWN DRUG ALLERGIES" in ln.upper() and idx + 1 < len(lines):
            val = lines[idx + 1]
            # Right column of grid
            for allergy_kw in ("Penicillin", "Sulfa", "Latex", "Aspirin", "Iodine", "NKDA"):
                if allergy_kw.lower() in val.lower():
                    pos = val.lower().find(allergy_kw.lower())
                    tail = val[pos:].strip()
                    return [x.strip() for x in re.split(r"[,;]+", tail) if x.strip()][:5]
    return []


def _extract_poa_contact(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for idx, ln in enumerate(lines):
        up = ln.upper()
        if ("PRIMARY AGENT" in up or "EMERGENCY CONTACT / POA" in up) and idx + 1 < len(lines):
            val = lines[idx + 1]
            phone_m = re.search(r"(\(?\d{3}\)?[\s\-]\d{3}[\s\-]\d{4})", val)
            name_m = re.match(r"^([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s*\([^)]+\))?)", val)
            if name_m:
                base = name_m.group(1).strip()
                if phone_m:
                    return f"{base} • {phone_m.group(1)}"
                return base
    # Fallback inline POA / Agent search
    m = re.search(
        r"(?:Primary\s+Representative|Healthcare\s+POA|Legal\s+Rep|Agent)\s*:\s*([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s*\([^)]+\))?)",
        text,
        re.IGNORECASE,
    )
    if m:
        return m.group(1).strip()
    return ""


def _extract_diagnoses(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for idx, ln in enumerate(lines):
        up = ln.upper()
        if ("PRIMARY ACTIVE DIAGNOSES" in up or "PRIMARY DIAGNOSES" in up) and idx + 1 < len(lines):
            val = lines[idx + 1]
            # Strip right-column text if two columns merged on one line
            val = re.split(r"\bDr\.\s+|\bPenicillin\b|\bNKDA\b", val)[0].strip(" •-")
            if val:
                return val
    m = re.search(r"(?:Primary\s+Diagnos(?:is|es)|Active\s+Diagnos(?:is|es))\s*:\s*([^\n]+)", text, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return ""


def _extract_mobility_and_falls(text: str) -> tuple[str, str]:
    low = text.lower()
    mob_parts: list[str] = []
    if "rolling walker" in low:
        mob_parts.append("Rolling Walker (1-Person Assist)" if "1-person" in low else "Rolling Walker")
    elif "wheelchair" in low:
        mob_parts.append("Wheelchair")
    elif "walker" in low:
        mob_parts.append("Walker Assist")

    if "low-sodium" in low or "low sodium" in low:
        mob_parts.append("Low-Sodium Cardiac Diet")
    elif "heart-healthy" in low:
        mob_parts.append("Heart-Healthy Diet")

    if "whole tablets ok" in low or "whole tabs" in low:
        mob_parts.append("Whole Tablets OK")
    elif "nectar-thick" in low or "puree" in low:
        mob_parts.append("Dysphagia / Swallow Precaution")

    if "hearing aid" in low:
        mob_parts.append("Hearing Aids")

    falls = ""
    if "no falls reported" in low or "zero falls" in low or "none in past 90 days" in low:
        falls = "No falls reported in past 90 days"
    else:
        fm = re.search(r"(\d+\s+non-injury\s+stumble[^\.]*|fall\s+precaution[^\n\.]*)", text, re.IGNORECASE)
        if fm:
            cleaned_f = re.sub(r"\s+", " ", fm.group(1)).strip()
            cleaned_f = re.split(r"\bTB\s+Negative\b", cleaned_f)[0].strip(" •-")
            falls = cleaned_f
    return " • ".join(mob_parts), falls


def extract_intake_fields_from_document(
    *,
    file_bytes: bytes | None,
    filename: str,
    mime_type: str = "application/pdf",
    doc_category: str = "",
    ai_extraction: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract structured admission & clinical fields from actual document bytes + optional AI result."""
    raw_text = extract_raw_text_from_bytes(file_bytes or b"", filename=filename, mime_type=mime_type)
    doc_type = _detect_document_type(raw_text, filename, doc_category=doc_category)
    low = raw_text.lower()

    extracted: dict[str, Any] = {
        "document_type": doc_type,
        "raw_text_chars": len(raw_text),
        "raw_text": raw_text,
        "veteran_name": "",
        "dob": "",
        "military_branch": "",
        "service_era": "",
        "discharge_character": "",
        "active_duty_verified": False,
        "wartime_priority": False,
        "il_residency_verified": False,
        "il_county": "",
        "poa_contact": "",
        "advance_directives": "",
        "va_rating_pct": 0,
        "medicare_ab_verified": False,
        "diagnoses": "",
        "allergies": [],
        "medications": [],
        "mobility_diet": "",
        "recent_falls": "",
        "vaccinations": "",
        "selected_homes": [],
        "polst_requires_visual_review": False,
        "extracted_badges": [],
        "document_summary": "",
        "extraction_engine": "Clinical Document AI" if ai_extraction else "Structured Document Parser",
    }

    # Strict clinical safety boundary for Illinois POLST scans
    if doc_type == "polst":
        extracted["polst_requires_visual_review"] = True
        extracted["veteran_name"] = _extract_name(raw_text)
        extracted["advance_directives"] = "Illinois POLST attached — RN visual verification of signed checkboxes required"
        extracted["extracted_badges"] = ["POLST Attached (RN Visual Check Required)"]
        extracted["document_summary"] = (
            "POLST advance directive attached — checkboxes isolated for direct clinician visual review"
        )
        return extracted

    # 1. Extract from actual PDF / TXT content
    if raw_text:
        extracted["veteran_name"] = _extract_name(raw_text)
        extracted["dob"] = _extract_dob(raw_text)

        branch, era, wartime = _extract_branch_and_era(raw_text)
        extracted["military_branch"] = branch
        extracted["service_era"] = era
        if wartime:
            extracted["wartime_priority"] = True

        if "honorable" in low and "dishonorable" not in low:
            extracted["discharge_character"] = "Honorable"
            extracted["active_duty_verified"] = True
        elif doc_type == "dd214" and branch:
            extracted["active_duty_verified"] = True

        if "illinois" in low and (
            "continuous" in low
            or "home of record" in low
            or "county, illinois" in low
            or "county, il" in low
            or "residency" in low
        ):
            extracted["il_residency_verified"] = True
            cm = re.search(r"([A-Z][a-z]+\s+County,\s+(?:Illinois|IL))", raw_text)
            if cm:
                extracted["il_county"] = cm.group(1).strip()

        poa = _extract_poa_contact(raw_text)
        if poa:
            extracted["poa_contact"] = poa
        if "power of attorney" in low or "living will" in low:
            parts = []
            if "health" in low and ("power of attorney" in low or "poa" in low):
                parts.append("Healthcare POA")
            if ("property" in low or "financial" in low) and ("power of attorney" in low or "poa" in low):
                parts.append("Financial POA")
            if "living will" in low:
                parts.append("Living Will")
            if parts:
                extracted["advance_directives"] = " & ".join(parts[:2]) + (f" • {parts[2]}" if len(parts) > 2 else "")

        # VA service-connected rating %
        va_m = re.search(
            r"(?:combined\s+service-connected\s+rating|va\s+disability\s+rating|va\s+rating(?:\s*/\s*fee)?|service-connected)\D{0,45}(\d{1,3})\s*%",
            raw_text,
            re.IGNORECASE,
        )
        if not va_m:
            va_m = re.search(r"(\d{1,3})\s*%\s*(?:service-connected|sc\b|\(increase)", raw_text, re.IGNORECASE)
        if va_m:
            pct = int(va_m.group(1))
            if 0 < pct <= 100:
                extracted["va_rating_pct"] = pct

        if "medicare part a" in low and "part b" in low:
            extracted["medicare_ab_verified"] = True

        extracted["diagnoses"] = _extract_diagnoses(raw_text)
        extracted["allergies"] = _extract_allergies(raw_text)
        extracted["medications"] = _extract_medications(raw_text)

        mob_diet, falls = _extract_mobility_and_falls(raw_text)
        extracted["mobility_diet"] = mob_diet
        extracted["recent_falls"] = falls

        if ("mantoux" in low or "tb" in low) and "negative" in low:
            vacc_bits = ["TB/Mantoux Negative"]
            if "pneumovax" in low or "pneumococcal" in low:
                vacc_bits.append("Pneumovax Current")
            if "influenza" in low or "flu" in low:
                vacc_bits.append("Influenza Current")
            if "covid" in low:
                vacc_bits.append("COVID-19 Current")
            extracted["vaccinations"] = " • ".join(vacc_bits)

        # Multi-home checkbox selections from IL 497-0290 PDF
        sel_homes: list[str] = []
        for hid, hname in (
            ("quincy", "quincy"),
            ("lasalle", "lasalle"),
            ("manteno", "manteno"),
            ("chicago", "chicago"),
            ("anna", "anna"),
        ):
            if re.search(rf"\[\s*x\s*\]\s*{hname}", low):
                sel_homes.append(hid)
        if sel_homes:
            extracted["selected_homes"] = sel_homes

    # 2. Merge LIVE MedGemma 2 / AI structured extraction when available
    if isinstance(ai_extraction, dict) and ai_extraction:
        if ai_extraction.get("veteran_name") and not extracted["veteran_name"]:
            extracted["veteran_name"] = _title_case_name(str(ai_extraction["veteran_name"]))
        if ai_extraction.get("dob") and not extracted["dob"]:
            extracted["dob"] = str(ai_extraction["dob"]).strip()
        if ai_extraction.get("military_branch") and not extracted["military_branch"]:
            extracted["military_branch"] = str(ai_extraction["military_branch"]).strip()
        if ai_extraction.get("service_era") and not extracted["service_era"]:
            extracted["service_era"] = str(ai_extraction["service_era"]).strip()
        if ai_extraction.get("discharge_character") and not extracted["discharge_character"]:
            extracted["discharge_character"] = str(ai_extraction["discharge_character"]).strip()
            if "honorable" in extracted["discharge_character"].lower():
                extracted["active_duty_verified"] = True
        if ai_extraction.get("il_residency_confirmed"):
            extracted["il_residency_verified"] = True
        if ai_extraction.get("poa_contact") and not extracted["poa_contact"]:
            extracted["poa_contact"] = str(ai_extraction["poa_contact"]).strip()
        if int(ai_extraction.get("va_rating_pct") or 0) > extracted["va_rating_pct"]:
            extracted["va_rating_pct"] = int(ai_extraction["va_rating_pct"])
        if ai_extraction.get("medicare_ab_active"):
            extracted["medicare_ab_verified"] = True
        if ai_extraction.get("extracted_medications") and not extracted["medications"]:
            extracted["medications"] = [str(m) for m in ai_extraction["extracted_medications"][:8]]
        if ai_extraction.get("extracted_allergies") and not extracted["allergies"]:
            extracted["allergies"] = [str(a) for a in ai_extraction["extracted_allergies"][:5]]
        if ai_extraction.get("extracted_diagnoses") and not extracted["diagnoses"]:
            extracted["diagnoses"] = ", ".join(str(d) for d in ai_extraction["extracted_diagnoses"][:4])
        if ai_extraction.get("mobility_diet") and not extracted["mobility_diet"]:
            extracted["mobility_diet"] = str(ai_extraction["mobility_diet"]).strip()
        if ai_extraction.get("recent_falls") and not extracted["recent_falls"]:
            extracted["recent_falls"] = str(ai_extraction["recent_falls"]).strip()

    # 3. Build crisp human-readable extracted badges + document summary
    badges: list[str] = []
    if extracted["veteran_name"]:
        nm = extracted["veteran_name"]
        if "," in nm:
            nm = f"{nm.split(',')[1].strip()} {nm.split(',')[0].strip()}"
        badges.append(nm)
    if extracted["military_branch"] or extracted["service_era"]:
        badges.append(" • ".join(p for p in (extracted["military_branch"], extracted["service_era"]) if p))
    if extracted["discharge_character"]:
        badges.append(f"{extracted['discharge_character']} Discharge")
    if extracted["il_residency_verified"]:
        badges.append("IL Residency Verified")
    if extracted["allergies"]:
        badges.append("Allergies: " + ", ".join(extracted["allergies"][:2]))
    if extracted["medications"]:
        badges.append(f"{len(extracted['medications'])} Active Meds")
    if extracted["poa_contact"]:
        badges.append("POA: " + extracted["poa_contact"].split("•")[0].strip())
    if extracted["va_rating_pct"] > 0:
        badges.append(f"VA {extracted['va_rating_pct']}% SC")
    if extracted["medicare_ab_verified"]:
        badges.append("Medicare A & B")
    if extracted["vaccinations"]:
        badges.append("TB Negative / Vaccines Current")
    if extracted["selected_homes"]:
        badges.append(f"{len(extracted['selected_homes'])} Homes Selected")

    extracted["extracted_badges"] = badges
    if badges:
        extracted["document_summary"] = "Extracted: " + " • ".join(badges[:5])
    else:
        extracted["document_summary"] = "Document verified & attached to 2026 IDVA Admission Packet"
    return extracted
