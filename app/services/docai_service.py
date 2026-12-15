"""Document AI OCR (Pages 1-2 ONLY) + strict Page 3 POLST image isolation + GCS V4 signed URLs."""

from __future__ import annotations

import io
import re
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium
from PIL import Image

from app.config import DEMO_ROOT, Settings
from app.models import TelemetryRecord
from app.services.rules_engine import evaluate_medication_ocr

GENERATED_FIXTURES_DIR = DEMO_ROOT / "fixtures" / "generated"

# Calibrated fallback normalized bbox for Carvedilol full row on Page 2
CARVEDILOL_FALLBACK_BBOX = (0.06, 0.195, 0.65, 0.256)


def split_pdf_pages_1_2_only(pdf_path: Path) -> dict[str, Any]:
    """Render Pages 1 and 2 ONLY to PNG + a 2-page PDF subset.

    Page 3 (IDPH POLST) is NEVER extracted for OCR or AI processing — it is kept
    exclusively as an unaltered scan image (`polst_original_scan.png`).
    """
    doc = pdfium.PdfDocument(str(pdf_path))
    if len(doc) < 2:
        raise ValueError(f"Expected at least 2 pages in discharge packet, got {len(doc)}")

    p1_img = doc[0].render(scale=2.0).to_pil().convert("RGB")
    p2_img = doc[1].render(scale=2.0).to_pil().convert("RGB")

    p1_buf = io.BytesIO()
    p1_img.save(p1_buf, format="PNG")

    p2_buf = io.BytesIO()
    p2_img.save(p2_buf, format="PNG")

    two_page_pdf_buf = io.BytesIO()
    p1_img.save(
        two_page_pdf_buf,
        format="PDF",
        save_all=True,
        append_images=[p2_img],
        resolution=144.0,
    )

    return {
        "page_1_png_bytes": p1_buf.getvalue(),
        "page_2_png_bytes": p2_buf.getvalue(),
        "pages_1_2_pdf_bytes": two_page_pdf_buf.getvalue(),
        "source_page_count": len(doc),
        "pages_sent_to_ocr": 2,
        "polst_page_isolated": len(doc) >= 3,
    }


def crop_carvedilol_region(
    page_2_png_bytes: bytes,
    normalized_bbox: tuple[float, float, float, float] | None = None,
) -> bytes:
    """Crop the Carvedilol row from Page 2 using normalized coordinates (0..1)."""
    img = Image.open(io.BytesIO(page_2_png_bytes)).convert("RGB")
    w, h = img.size
    x0, y0, x1, y1 = normalized_bbox or CARVEDILOL_FALLBACK_BBOX
    pad_x = int(0.015 * w)
    pad_y = int(0.01 * h)
    box = (
        max(0, int(x0 * w) - pad_x),
        max(0, int(y0 * h) - pad_y),
        min(w, int(x1 * w) + pad_x),
        min(h, int(y1 * h) + pad_y),
    )
    cropped = img.crop(box)
    out = io.BytesIO()
    cropped.save(out, format="PNG")
    return out.getvalue()


class DocAIService:
    """Runs Google Cloud Document AI OCR strictly on Pages 1-2 and manages V4 GCS Signed URLs."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any = None
        self._storage_client: Any = None

    def _docai(self) -> Any:
        if self._client is None:
            from google.cloud import documentai_v1 as documentai

            self._client = documentai.DocumentProcessorServiceClient(
                client_options={
                    "api_endpoint": f"{self.settings.docai_location}-documentai.googleapis.com"
                }
            )
        return self._client

    def _gcs(self) -> Any:
        if self._storage_client is None:
            from google.cloud import storage

            self._storage_client = storage.Client(project=self.settings.gcp_project_id)
        return self._storage_client

    def process_pages_1_and_2(self, pdf_path: Path) -> dict[str, Any]:
        """LIVE Document AI OCR strictly on Pages 1-2 (Page 3 POLST isolated before OCR)."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("DocAIService.process_pages_1_and_2 requires DEMO_MODE=LIVE.")
        if not self.settings.docai_processor_id:
            raise RuntimeError("DOCAI_PROCESSOR_ID is not configured in environment/.env.")

        t0 = time.perf_counter()
        split = split_pdf_pages_1_2_only(pdf_path)

        from google.cloud import documentai_v1 as documentai

        client = self._docai()
        processor_name = client.processor_path(
            self.settings.gcp_project_id,
            self.settings.docai_location,
            self.settings.docai_processor_id,
        )
        request = documentai.ProcessRequest(
            name=processor_name,
            raw_document=documentai.RawDocument(
                content=split["pages_1_2_pdf_bytes"],
                mime_type="application/pdf",
            ),
        )
        result = client.process_document(request=request)
        document = result.document
        full_text = document.text or ""

        # Locate Carvedilol line & empirical confidence + normalized_vertices on Page 2 (index 1).
        # Never invent fallback strings or synthetic confidence values if OCR omits them.
        carvedilol_conf: float | None = None
        carvedilol_dose_text: str | None = None
        carvedilol_bbox: tuple[float, float, float, float] | None = None

        if len(document.pages) >= 2:
            page2 = document.pages[1]
            carvedilol_y_center: float | None = None
            row_parts: list[str] = []
            row_confs: list[float] = []
            for line in page2.lines:
                line_text = self._extract_layout_text(line.layout, full_text).strip()
                if "carvedilol" in line_text.lower():
                    verts = list(line.layout.bounding_poly.normalized_vertices)
                    if verts:
                        xs = [float(v.x) for v in verts]
                        ys = [float(v.y) for v in verts]
                        carvedilol_y_center = (min(ys) + max(ys)) / 2.0
                        # Expand crop across the full medication + dose + frequency columns
                        carvedilol_bbox = (min(xs), min(ys) - 0.01, max(max(xs), 0.64), max(ys) + 0.01)
                    break

            if carvedilol_y_center is not None:
                for line in page2.lines:
                    verts = list(line.layout.bounding_poly.normalized_vertices)
                    if not verts:
                        continue
                    ys = [float(v.y) for v in verts]
                    yc = (min(ys) + max(ys)) / 2.0
                    if abs(yc - carvedilol_y_center) <= 0.025:
                        txt = self._extract_layout_text(line.layout, full_text).strip()
                        if txt:
                            row_parts.append(txt)
                        raw_conf = getattr(line.layout, "confidence", None)
                        if raw_conf is not None and raw_conf > 0:
                            row_confs.append(float(raw_conf))

            if row_parts:
                combined_row = " ".join(row_parts)
                m_dose = re.search(r"(\d[\d\.\s]{0,5}\s*mg\b(?:\s*PO)?)", combined_row, re.IGNORECASE)
                carvedilol_dose_text = m_dose.group(1).strip() if m_dose else combined_row
                carvedilol_conf = min(row_confs) if row_confs else None

        if carvedilol_dose_text is None:
            m = re.search(r"Carvedilol[^\n]{0,40}", full_text, re.IGNORECASE)
            if m:
                carvedilol_dose_text = m.group(0).strip()

        flag = evaluate_medication_ocr("Carvedilol", carvedilol_dose_text, carvedilol_conf)
        crop_bytes = crop_carvedilol_region(split["page_2_png_bytes"], carvedilol_bbox)
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)

        return {
            "raw_text": full_text,
            "page_1_png_bytes": split["page_1_png_bytes"],
            "page_2_png_bytes": split["page_2_png_bytes"],
            "smudge_crop_png_bytes": crop_bytes,
            "pages_sent_to_ocr": 2,
            "polst_page_isolated": split["polst_page_isolated"],
            "ocr_findings": {
                "carvedilol_flag": flag.model_dump(),
                "carvedilol_bbox": carvedilol_bbox or CARVEDILOL_FALLBACK_BBOX,
                "pages_processed": 2,
                "polst_excluded_from_ocr": True,
            },
            "telemetry": TelemetryRecord(
                service="Document AI",
                model_or_api=f"Enterprise OCR ({self.settings.docai_processor_id})",
                endpoint_region=f"{self.settings.docai_location}-documentai.googleapis.com",
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK" if flag.severity != "NOT_FOUND" else "ERROR",
                detail=(
                    f"Processed Pages 1-2 ONLY (Page 3 POLST isolated). "
                    f"Carvedilol severity={flag.severity}, conf={flag.ocr_confidence}, flagged={flag.flagged}"
                ),
            ).model_dump(),
        }

    @staticmethod
    def _extract_layout_text(layout: Any, full_text: str) -> str:
        segments = getattr(getattr(layout, "text_anchor", None), "text_segments", [])
        parts: list[str] = []
        for seg in segments:
            start = int(getattr(seg, "start_index", 0) or 0)
            end = int(getattr(seg, "end_index", 0) or 0)
            parts.append(full_text[start:end])
        return "".join(parts)

    def upload_and_sign_png(self, blob_name: str, png_bytes: bytes) -> str:
        """Upload PNG bytes to GCS and return a keyless 2-hour V4 signed URL (LIVE) or local path."""
        if self.settings.demo_mode.upper() == "REPLAY":
            local_out = Path(self.settings.captures_dir) / "rendered" / Path(blob_name).name
            local_out.parent.mkdir(parents=True, exist_ok=True)
            local_out.write_bytes(png_bytes)
            return f"{self.settings.studio_base_url.rstrip('/')}/api/assets/rendered/{local_out.name}"

        import google.auth
        from google.auth.transport.requests import Request

        bucket = self._gcs().bucket(self.settings.gcs_fixtures_bucket)
        blob = bucket.blob(blob_name)
        blob.upload_from_string(png_bytes, content_type="image/png")

        credentials, _ = google.auth.default()
        if not credentials.valid:
            credentials.refresh(Request())

        sa_email = getattr(credentials, "service_account_email", None) or (
            self.settings.runtime_service_account
        )
        return blob.generate_signed_url(
            version="v4",
            expiration=timedelta(seconds=self.settings.signed_url_ttl_seconds),
            method="GET",
            service_account_email=sa_email,
            access_token=credentials.token,
        )
