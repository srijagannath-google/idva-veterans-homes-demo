"""Generate 100% synthetic multimedia demo fixtures for the IDVA Leadership Offsite.

Produces:
  1. fixtures/generated/hines_discharge_fax.pdf  (3-page synthetic fax packet representing a
     30-page hospital discharge: Page 1 header w/ synthetic SSN 900-00-1234, Page 2 med list
     with deliberate toner smudge over Carvedilol 12.5 mg -> looks like 125 mg?, Page 3
     unaltered synthetic IDPH POLST form).
  2. fixtures/generated/page_1.png, page_2.png, polst_original_scan.png (pre-split images;
     Page 3 POLST is strictly isolated image-only and NEVER passed to OCR or Decisions API).
  3. (When --tts is passed with active GCP credentials) 5 synthetic 16kHz mono 16-bit PCM WAV
     voice clips generated via Google Cloud Text-to-Speech (openly labeled as synthetic clips).
"""

from __future__ import annotations

import argparse
import io
import random
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFilter
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

FIXTURES_DIR = Path(__file__).resolve().parent
OUT_DIR = FIXTURES_DIR / "generated"

SYNTHETIC_AUDIO_SCRIPTS = [
    {
        "filename": "carmen_9pm_question_es.wav",
        "language_code": "es-US",
        "voice_name": "es-US-Studio-B",
        "label": "Synthetic voice clip — Carmen 9:00 PM Spanish question (Moment 01)",
        "text": (
            "Buenas noches. Mi esposo Ray es veterano de Vietnam y necesita cuidado de memoria "
            "en el hogar de veteranos de LaSalle. ¿Cómo aplicamos para LaSalle y qué documentos "
            "necesitamos reunir mañana?"
        ),
    },
    {
        "filename": "carmen_know_me_story_es.wav",
        "language_code": "es-US",
        "voice_name": "es-US-Studio-B",
        "label": "Synthetic voice clip — Carmen Spanish Know Me story (Moment 02)",
        "text": (
            "Por favor llámenlo Ray, nunca Raymond. Sirvió en el Ejército en Vietnam, usa un "
            "audífono en el oído derecho así que hablen de frente con calma, y siempre digan su "
            "nombre antes de tocarlo. Le encanta el café negro y la música Motown clásica."
        ),
    },
    {
        "filename": "rn_bedside_dictation_18s.wav",
        "language_code": "en-US",
        "voice_name": "en-US-Studio-O",
        "label": "Synthetic voice clip — Evening RN bedside dictation (Moment 03)",
        "text": (
            "Evening nursing note for resident Raymond Delgado, called Ray, in room two fourteen. "
            "Resting quietly after dinner, drank half his fluids, no new medication changes tonight, "
            "did appear slightly unsteady walking to the restroom. Will continue routine rounds."
        ),
    },
    {
        "filename": "nurse_call_carmen_en.wav",
        "language_code": "en-US",
        "voice_name": "en-US-Studio-O",
        "label": "Synthetic voice clip — Nurse warm English greeting to Carmen (Moment 04)",
        "text": (
            "Hello Carmen, this is Sarah calling from the LaSalle Veterans' Home. Ray is comfortable "
            "and resting nicely this evening, and our aide noticed his weight drifted down about five "
            "percent this month. We already confirmed the weight and looped in our dietitian, and I "
            "wanted to call you personally to check on his favorite meals from home."
        ),
    },
    {
        "filename": "carmen_call_reply_es.wav",
        "language_code": "es-US",
        "voice_name": "es-US-Studio-B",
        "label": "Synthetic voice clip — Carmen Spanish reply on wellness call (Moment 04)",
        "text": (
            "Muchas gracias por llamarme, Sarah. Eso me tranquiliza mucho. A Ray siempre le abre "
            "el apetito la sopa de pollo calientita y su café negro por la mañana. Mañana paso "
            "a visitarlo después del mediodía."
        ),
    },
]


def _draw_fax_header(c: canvas.Canvas, page_num: int, total: int) -> None:
    c.setFont("Courier-Bold", 8.5)
    c.drawString(
        0.55 * inch,
        10.55 * inch,
        f"FROM: HINES VA HOSPITAL DISCHARGE DESK   "
        f"TO: IVH LASALLE ADMISSIONS   PAGE {page_num:02d}/{total:02d}",
    )
    c.setLineWidth(0.8)
    c.line(0.55 * inch, 10.45 * inch, 7.95 * inch, 10.45 * inch)
    c.setFont("Helvetica-Bold", 8)
    c.setFillColorRGB(0.28, 0.34, 0.42)
    c.drawRightString(7.95 * inch, 0.42 * inch, "CONFIDENTIAL HOSPITAL TRANSFER PACKET — IVH LASALLE ADMISSIONS")
    c.setFillColorRGB(0, 0, 0)


def build_clean_fax_pdf(pdf_path: Path) -> None:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)

    # ---- PAGE 1: Transfer Header with Synthetic SSN ----
    _draw_fax_header(c, 1, 3)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(0.6 * inch, 9.95 * inch, "HOSPITAL TO VETERANS' HOME DISCHARGE SUMMARY")
    c.setFont("Helvetica", 10)
    c.drawString(0.6 * inch, 9.68 * inch, "Edward Hines, Jr. VA Hospital — Geriatric Transition Packet")

    c.setLineWidth(0.5)
    c.rect(0.6 * inch, 7.75 * inch, 7.3 * inch, 1.7 * inch)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(0.75 * inch, 9.15 * inch, "Patient Name: DELGADO, RAYMOND (\"Ray\")")
    c.drawString(4.6 * inch, 9.15 * inch, "DOB: 04/18/1943 (Age 83)")
    c.setFont("Courier-Bold", 11)
    c.drawString(0.75 * inch, 8.80 * inch, "SSN: 900-00-1234")
    c.setFont("Helvetica", 10.5)
    c.drawString(4.6 * inch, 8.80 * inch, "Service: U.S. Army — Vietnam")
    c.drawString(0.75 * inch, 8.45 * inch, "Receiving Facility: Illinois Veterans' Home at LaSalle (Memory Care)")
    c.drawString(0.75 * inch, 8.12 * inch, "Primary Representative: Carmen Delgado (Wife · Prefers Spanish)")
    c.drawString(0.75 * inch, 7.86 * inch, "Allergies: NKDA (No Known Drug Allergies)")

    c.setFont("Helvetica-Bold", 11.5)
    c.drawString(0.6 * inch, 7.25 * inch, "Hospital Course Summary")
    c.setFont("Helvetica", 10.5)
    lines = [
        "83-year-old Army Vietnam veteran admitted after ground-level fall at home in Streator, IL.",
        "No fracture on imaging. Mild orthostatic dizziness evaluated; cardiac regimen stabilized on",
        "Carvedilol and Lisinopril. Progressive dementia noted; family requested transition to LaSalle",
        "Memory Care. Wears right-ear hearing aid; speaks Spanish comfortably with wife Carmen.",
        "Attached: Page 2 Medication Reconciliation Table · Page 3 Signed IDPH POLST (Original Scan).",
    ]
    y = 6.95 * inch
    for line in lines:
        c.drawString(0.6 * inch, y, line)
        y -= 0.28 * inch
    c.showPage()

    # ---- PAGE 2: Medication Reconciliation Table (Decimal Smudge Target) ----
    _draw_fax_header(c, 2, 3)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(0.6 * inch, 9.95 * inch, "DISCHARGE MEDICATION RECONCILIATION ORDERS")
    c.setFont("Helvetica", 10)
    c.drawString(0.6 * inch, 9.68 * inch, "Patient: DELGADO, RAYMOND (\"Ray\") · Transferring To: IVH LaSalle · Verify All Doses Beside Scan")

    # Table headers
    c.setFillColorRGB(0.92, 0.94, 0.97)
    c.rect(0.6 * inch, 8.85 * inch, 7.3 * inch, 0.42 * inch, fill=1, stroke=1)
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(0.75 * inch, 9.00 * inch, "Medication")
    c.drawString(2.75 * inch, 9.00 * inch, "Dose & Route")
    c.drawString(4.55 * inch, 9.00 * inch, "Frequency")
    c.drawString(5.70 * inch, 9.00 * inch, "Clinical Notes")

    meds = [
        ("Carvedilol", "12.5 mg PO", "BID", "Hold if SBP < 100 or HR < 55"),
        ("Lisinopril", "10 mg PO", "Daily", "Hypertension"),
        ("Donepezil", "5 mg PO", "QHS", "Memory care support"),
        ("Acetaminophen", "500 mg PO", "Q6H PRN", "Mild joint pain (max 2g/24h)"),
    ]
    y = 8.35 * inch
    for idx, (med, dose, freq, note) in enumerate(meds):
        c.rect(0.6 * inch, y - 0.12 * inch, 7.3 * inch, 0.56 * inch, fill=0, stroke=1)
        c.setFont("Courier-Bold" if idx == 0 else "Helvetica", 12 if idx == 0 else 10.5)
        c.drawString(0.75 * inch, y + 0.08 * inch, med)
        c.drawString(2.75 * inch, y + 0.08 * inch, dose)
        c.setFont("Helvetica", 10.0)
        c.drawString(4.55 * inch, y + 0.08 * inch, freq)
        c.setFont("Helvetica", 9.5)
        c.drawString(5.70 * inch, y + 0.08 * inch, note)
        y -= 0.58 * inch

    c.setFont("Helvetica-Oblique", 9.5)
    c.drawString(0.6 * inch, 5.4 * inch, "Attending Physician Signature: /s/ M. Patel, MD · Faxed 16:40 CST")
    c.showPage()

    # ---- PAGE 3: Synthetic IDPH POLST (Strictly Unaltered Scan-Only Page) ----
    _draw_fax_header(c, 3, 3)
    c.setFillColorRGB(0.99, 0.91, 0.94)
    c.rect(0.55 * inch, 0.8 * inch, 7.4 * inch, 9.45 * inch, fill=1, stroke=1)
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica-Bold", 12.2)
    c.drawString(0.75 * inch, 9.8 * inch, "ILLINOIS PRACTITIONER ORDERS FOR LIFE-SUSTAINING TREATMENT (POLST)")
    c.setFont("Helvetica-Bold", 9.5)
    c.setFillColorRGB(0.55, 0.08, 0.25)
    c.drawString(0.75 * inch, 9.52 * inch, "OFFICIAL ORIGINAL SCAN ONLY — VERIFY HANDWRITTEN CHECKBOXES DIRECTLY ON SCAN")
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica", 10.5)
    c.drawString(0.75 * inch, 9.10 * inch, "Patient: DELGADO, RAYMOND · DOB: 04/18/1943 · Legal Rep: Carmen Delgado")
    c.rect(0.75 * inch, 7.65 * inch, 6.95 * inch, 1.2 * inch)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.90 * inch, 8.55 * inch, "Section A: Cardiopulmonary Resuscitation (CPR)")
    c.setFont("Helvetica", 10.5)
    c.drawString(1.05 * inch, 8.20 * inch, "[ X ] Attempt Resuscitation / CPR     [   ] Do Not Attempt Resuscitation / DNR")
    c.drawString(1.05 * inch, 7.88 * inch, "Clinician must verify original handwritten checkbox and signatures directly on scan.")
    c.rect(0.75 * inch, 6.20 * inch, 6.95 * inch, 1.25 * inch)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.90 * inch, 7.15 * inch, "Section B: Medical Interventions")
    c.setFont("Helvetica", 10.5)
    c.drawString(1.05 * inch, 6.80 * inch, "[   ] Full Treatment   [ X ] Selective Treatment   [   ] Comfort-Focused Treatment")
    c.drawString(1.05 * inch, 6.45 * inch, "Signed: Carmen Delgado (Legal Rep) · M. Patel, MD · Date: 12/15/2026")
    c.showPage()
    c.save()

    # Render to realistic fax-scanned PNGs, add controlled toner smudge on Page 2 Carvedilol decimal
    raw_pdf = buf.getvalue()
    doc = pdfium.PdfDocument(raw_pdf)
    rendered_pages: list[Image.Image] = []
    rng = random.Random(20270113)

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        pil_img = page.render(scale=2.0).to_pil().convert("RGB")
        if page_idx in (0, 1):
            # Subtle fax scan speckle + slight 0.4 deg tilt on Pages 1-2
            draw = ImageDraw.Draw(pil_img)
            w, h = pil_img.size
            for _ in range(180):
                px = rng.randint(0, w - 1)
                py = rng.randint(0, h - 1)
                gray = rng.randint(150, 210)
                draw.point((px, py), fill=(gray, gray, gray))
            if page_idx == 1:
                # Deliberate fax toner smudge directly on the decimal of "12.5 mg PO"
                # x=2.75 in -> ~396 px; "12.5" decimal sits right around x=2.99 * 144
                smudge_x = int(2.99 * 144)
                smudge_y = int((11.0 - 8.47) * 144)
                draw.ellipse(
                    (smudge_x - 10, smudge_y - 7, smudge_x + 12, smudge_y + 9),
                    fill=(235, 235, 235),
                )
                # Horizontal fax scan streak partially obscuring the decimal point
                draw.line(
                    (smudge_x - 36, smudge_y + 2, smudge_x + 56, smudge_y + 1),
                    fill=(175, 175, 175),
                    width=2,
                )
                pil_img = pil_img.filter(ImageFilter.GaussianBlur(radius=0.35))
            pil_img = pil_img.rotate(0.35 if page_idx == 1 else -0.25, fillcolor=(255, 255, 255))
        rendered_pages.append(pil_img)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rendered_pages[0].save(OUT_DIR / "page_1.png")
    rendered_pages[1].save(OUT_DIR / "page_2.png")
    rendered_pages[2].save(OUT_DIR / "polst_original_scan.png")

    rendered_pages[0].save(
        pdf_path,
        save_all=True,
        append_images=rendered_pages[1:],
        resolution=144.0,
    )
    print(f"Wrote synthetic 3-page fax PDF: {pdf_path}")
    print(f"Wrote pre-split page images in: {OUT_DIR}")


def generate_tts_wavs() -> None:
    """Synthesize 16kHz mono 16-bit PCM WAV clips using Google Cloud Text-to-Speech."""
    from google.cloud import texttospeech

    client = texttospeech.TextToSpeechClient()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for item in SYNTHETIC_AUDIO_SCRIPTS:
        synthesis_input = texttospeech.SynthesisInput(text=item["text"])
        voice = texttospeech.VoiceSelectionParams(
            language_code=item["language_code"],
            name=item["voice_name"],
        )
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.LINEAR16,
            sample_rate_hertz=16000,
        )
        resp = client.synthesize_speech(
            input=synthesis_input, voice=voice, audio_config=audio_config
        )
        out_path = OUT_DIR / item["filename"]
        out_path.write_bytes(resp.audio_content)
        dur_sec = max(len(resp.audio_content) - 44, 0) / (16000 * 2)
        print(f"Synthesized {out_path.name} ({dur_sec:.1f}s) — {item['label']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic IDVA demo fixtures.")
    parser.add_argument(
        "--tts",
        action="store_true",
        help="Also synthesize 16kHz PCM WAV voice clips via Google Cloud Text-to-Speech",
    )
    args = parser.parse_args()
    build_clean_fax_pdf(OUT_DIR / "hines_discharge_fax.pdf")
    try:
        from generate_packet_documents import generate_all_packet_documents
    except ImportError:
        from fixtures.generate_packet_documents import generate_all_packet_documents

    pkt_files = generate_all_packet_documents()
    print(f"Generated {len(pkt_files)} admission & clinical packet PDFs under app/static/docs/.")
    if args.tts:
        generate_tts_wavs()
    else:
        print("Skipped Cloud TTS WAV generation (pass --tts once gcloud ADC is authenticated).")


if __name__ == "__main__":
    main()
