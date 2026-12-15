"""A2A Agent #2: IDVA Care Companion (Moments 02 Intake, 04 Weight Watch, 05 VA Survey Binder)."""

from __future__ import annotations

import json
from typing import Any

from app.agents.a2ui_builder import (
    build_agent_card,
    build_intake_workbench_surface,
    build_survey_binder_surface,
    build_weight_watch_surface,
    resolve_catalog_mode,
)
from app.agents.chart_specs import (
    build_weight_trend_vegalite_spec,
    render_vegalite_to_png,
    render_vegalite_to_svg,
)
from app.config import DEMO_ROOT, Settings
from app.services.decisions_service import DecisionsService
from app.services.docai_service import DocAIService, crop_carvedilol_region
from app.services.guardrail_service import GuardrailService
from app.services.replay_service import ReplayService
from app.services.rules_engine import (
    build_survey_binder,
    evaluate_weight_loss_30d,
)
from app.services.store_service import StateStore

CARE_STARTER_PROMPTS = [
    "Review Ray Delgado's Hines VA hospital discharge packet and Know Me card",
    "Show Ray Delgado's 28-day weight trend and bilingual call summary for Carmen",
    "Assemble Ray Delgado's federal VA survey binder",
    "Compare LaSalle and Manteno dementia de-escalation policies",
]

POLICY_PATH = DEMO_ROOT / "fixtures" / "policy_lasalle_manteno.json"
GENERATED_DIR = DEMO_ROOT / "fixtures" / "generated"


class CareCompanionAgent:
    """Serves Gemini Enterprise A2A requests for LaSalle nurses and Directors of Nursing."""

    def __init__(self, settings: Settings, store: StateStore) -> None:
        self.settings = settings
        self.store = store
        self.docai = DocAIService(settings)
        self.guardrails = GuardrailService(settings)
        self.decisions = DecisionsService(settings)
        self.replay = ReplayService(settings)

    def get_agent_card(self) -> dict[str, Any]:
        base = self.settings.a2a_base_url.rstrip("/")
        return build_agent_card(
            name="IDVA Care Companion",
            description=(
                "Nurse and DON Care Companion inside Gemini Enterprise for Illinois Veterans' Homes: "
                "hospital discharge intake verification (with Page 3 POLST scan-only isolation), "
                "Ray's 'Know Me' dignity card, 28-day weight watch & bilingual family outreach, "
                "and 11-item federal VA survey binder assembly."
            ),
            url=f"{base}/a2a/care",
            skills=[
                {
                    "id": "intake_workbench",
                    "name": "Admission Intake Workbench & Know Me Card",
                    "description": "Verifies smudged discharge doses against fax scan, isolates Page 3 POLST scan-only, and tracks Know Me approvals.",
                    "tags": ["intake", "med-rec", "polst", "know-me", "a2ui"],
                },
                {
                    "id": "weight_watch",
                    "name": "30-Day Weight Watch & Bilingual Call Summary",
                    "description": "Evaluates 38 CFR § 51.160 >=5% unintended weight loss with confirmed re-weigh and logs family outreach.",
                    "tags": ["weight-loss", "mds-section-k", "family-call", "a2ui"],
                },
                {
                    "id": "va_survey_binder",
                    "name": "Federal VA Survey Binder & Policy Compare",
                    "description": "Assembles deterministic 11-item VA survey evidence ledger (never auto-certified) and compares zero-PHI SOPs.",
                    "tags": ["survey-binder", "38-cfr-51", "policy-compare", "a2ui"],
                },
            ],
            starter_prompts=CARE_STARTER_PROMPTS,
        )

    def _asset_urls_for_intake(
        self,
        live_redacted_crop_bytes: bytes | None = None,
        live_redacted_p1_bytes: bytes | None = None,
    ) -> dict[str, str | None]:
        if (
            self.settings.demo_mode.upper() == "LIVE"
            and self.settings.docai_processor_id
            and live_redacted_crop_bytes is not None
        ):
            crop_url = self.docai.upload_and_sign_png(
                "intake/carvedilol_crop_redacted.png", live_redacted_crop_bytes
            )
            p1_url: str | None = (
                self.docai.upload_and_sign_png(
                    "intake/fax_page_1_redacted.png", live_redacted_p1_bytes
                )
                if live_redacted_p1_bytes is not None
                else None
            )
            p2_url = self.docai.upload_and_sign_png(
                "intake/fax_page_2.png",
                (GENERATED_DIR / "page_2.png").read_bytes(),
            )
            # Page 3 IDPH POLST stays strictly unaltered scan-only (never OCR'd or redacted)
            polst_url = self.docai.upload_and_sign_png(
                "intake/polst_original_scan.png",
                (GENERATED_DIR / "polst_original_scan.png").read_bytes(),
            )
            return {
                "page_1_redacted_url": p1_url,
                "page_2_url": p2_url,
                "crop_url": crop_url,
                "polst_url": polst_url,
            }

        crop_path = GENERATED_DIR / "carvedilol_crop_local.png"
        if not crop_path.exists() and (GENERATED_DIR / "page_2.png").exists():
            crop_path.write_bytes(crop_carvedilol_region((GENERATED_DIR / "page_2.png").read_bytes()))

        has_cap_p1 = (self.replay.captures_dir / "fax_page_1_redacted.png").exists()
        has_cap_crop = (self.replay.captures_dir / "carvedilol_crop.png").exists()
        # Never fall back to unredacted page_1.png under a 'Cloud DLP redacted' label
        return {
            "page_1_redacted_url": (
                "/api/assets/captures/fax_page_1_redacted.png" if has_cap_p1 else None
            ),
            "page_2_url": "/api/assets/fixtures/page_2.png",
            "crop_url": (
                "/api/assets/captures/carvedilol_crop.png"
                if has_cap_crop
                else "/api/assets/fixtures/carvedilol_crop_local.png"
            ),
            "polst_url": "/api/assets/fixtures/polst_original_scan.png",
        }

    def _run_intake_pipeline(
        self,
    ) -> tuple[
        dict[str, Any] | None,
        dict[str, Any] | None,
        bytes | None,
        bytes | None,
        str,
        list[dict[str, Any]],
    ]:
        """Run Moment 02 pipeline cleanly: LIVE sequential OCR->DLP(text+image)->Decisions OR explicit REPLAY."""
        telemetry: list[dict[str, Any]] = []
        if self.settings.demo_mode.upper() == "LIVE":
            if not self.settings.docai_processor_id:
                return None, None, None, None, "AWAITING_LIVE_CAPTURE", telemetry
            fax_pdf = GENERATED_DIR / "hines_discharge_fax.pdf"
            ocr_out = self.docai.process_pages_1_and_2(fax_pdf)
            telemetry.append(ocr_out["telemetry"])

            # Sequential Cloud DLP text + pixel redaction on Pages 1-2 BEFORE Decisions API / signed URLs
            redacted_text = self.guardrails.deidentify_text(ocr_out["raw_text"])
            redacted_p1 = self.guardrails.redact_image_bytes(ocr_out["page_1_png_bytes"])
            redacted_crop = self.guardrails.redact_image_bytes(ocr_out["smudge_crop_png_bytes"])

            decisions_out = self.decisions.score_intake(redacted_text)
            telemetry.append(decisions_out["telemetry"])
            return (
                ocr_out["ocr_findings"]["carvedilol_flag"],
                decisions_out,
                redacted_crop,
                redacted_p1,
                "OK",
                telemetry,
            )

        # Explicit REPLAY mode: load verified golden capture ONLY — never fabricate OCR confidences
        captured = self.replay.load_verified_json("moment02_intake.json")
        if captured["status"] == "OK":
            data = captured["data"]
            return (
                data["ocr_findings"]["carvedilol_flag"],
                data.get("decisions"),
                None,
                None,
                "OK",
                telemetry,
            )

        return None, None, None, None, "AWAITING_LIVE_CAPTURE", telemetry

    def handle_request(
        self,
        prompt_text: str = "",
        action_event: dict[str, Any] | None = None,
        client_extensions: list[str] | None = None,
        view_override: str | None = None,
        render_material_png: bool = True,
    ) -> dict[str, Any]:
        """Route Care Companion request to Intake (M2), Weight Watch (M4), or Survey Binder (M5)."""
        lower = (prompt_text or "").lower()
        ev_name = str((action_event or {}).get("name", ""))
        action_feedback = ""
        include_policy_compare = "compare" in lower or "manteno" in lower or ev_name == "compare_lasalle_manteno_sops"

        # Apply explicit clinician mutations first
        if ev_name == "confirm_carvedilol_dose":
            self.store.update_overlay(
                {
                    "intake_med_confirmed": True,
                    "intake_confirmed_by": "Sarah M., RN (LaSalle)",
                    "intake_confirmed_at": self.settings.demo_story_now,
                }
            )
            action_feedback = "Confirmed Carvedilol 12.5 mg PO BID against original fax scan (recorded in VA survey ledger)."
            view = "intake"
        elif ev_name == "approve_know_me_reviewer":
            self.store.update_overlay(
                {
                    "know_me_reviewer_approved": True,
                    "know_me_card": {"bilingual_reviewer_approved": True},
                }
            )
            action_feedback = "Recorded bilingual reviewer approval on Ray's 'Know Me' card."
            view = "intake"
        elif ev_name == "approve_know_me_family":
            self.store.update_overlay(
                {
                    "know_me_family_approved": True,
                    "know_me_card": {"family_approved": True},
                }
            )
            action_feedback = "Recorded Carmen Delgado's family approval on Ray's 'Know Me' card."
            view = "intake"
        elif ev_name == "log_family_call":
            ctx = (action_event or {}).get("context") or {}
            self.store.update_overlay(
                {
                    "family_call_logged": True,
                    "family_call_logged_at": self.settings.demo_story_now,
                    "family_call_summary_en": ctx.get(
                        "summary_en",
                        "Warm bilingual wellness call completed with Carmen Delgado. Confirmed Ray enjoys warm chicken soup and morning black coffee; Carmen will visit tomorrow after noon.",
                    ),
                    "family_call_summary_es": ctx.get(
                        "summary_es",
                        "Llamada cálida de bienestar completada con Carmen Delgado. Confirmó que Ray disfruta sopa de pollo caliente y café negro por la mañana; Carmen visitará mañana después del mediodía.",
                    ),
                }
            )
            action_feedback = "Logged approved bilingual family outreach summary to care record and VA survey ledger."
            view = "weight"
        elif ev_name in ("assemble_survey_binder", "compare_lasalle_manteno_sops"):
            view = "binder"
        elif view_override:
            view = view_override
        elif any(k in lower for k in ("binder", "survey", "audit", "compare", "manteno", "policy")):
            view = "binder"
        elif any(k in lower for k in ("weight", "carmen", "call", "dietitian", "nutrition")):
            view = "weight"
        else:
            view = "intake"

        overlay = self.store.get_overlay()
        chart_mode = resolve_catalog_mode(self.settings.a2ui_chart_mode, client_extensions)
        telemetry: list[dict[str, Any]] = []

        if view == "intake":
            (
                carvedilol_flag,
                decisions_out,
                redacted_crop_bytes,
                redacted_p1_bytes,
                capture_status,
                telemetry,
            ) = self._run_intake_pipeline()
            assets = self._asset_urls_for_intake(redacted_crop_bytes, redacted_p1_bytes)
            a2ui_messages = build_intake_workbench_surface(
                surface_id="idva_care_intake",
                overlay=overlay,
                carvedilol_flag=carvedilol_flag,
                decisions_payload=decisions_out,
                crop_image_url=assets["crop_url"],
                polst_image_url=assets["polst_url"],
                chart_mode=chart_mode,
                intake_capture_status=capture_status,
            )
            return {
                "agent": "IDVA Care Companion",
                "view": "intake",
                "intake_capture_status": capture_status,
                "carvedilol_flag": carvedilol_flag,
                "decisions": decisions_out,
                "assets": assets,
                "overlay": overlay.model_dump(),
                "summary_text": action_feedback
                or "Loaded Ray Delgado's hospital discharge intake workbench (Page 2 Carvedilol crop & Page 3 IDPH POLST strictly scan-only) and 'Know Me' dignity card.",
                "telemetry": telemetry,
                "a2ui_messages": a2ui_messages,
            }

        if view == "weight":
            weights = self.store.get_weight_history()
            alert = evaluate_weight_loss_30d(weights, self.settings.demo_story_now)
            spec = build_weight_trend_vegalite_spec(weights, alert)
            svg = render_vegalite_to_svg(spec)
            png_url = (
                self.docai.upload_and_sign_png(
                    "charts/ray_weight_28d.png", render_vegalite_to_png(spec)
                )
                if render_material_png and chart_mode == "material_png"
                else None
            )
            a2ui_messages = build_weight_watch_surface(
                surface_id="idva_care_weight_watch",
                overlay=overlay,
                weight_alert=alert,
                weight_spec=spec,
                chart_mode=chart_mode,
                weight_png_url=png_url,
                weight_svg=svg,
            )
            return {
                "agent": "IDVA Care Companion",
                "view": "weight",
                "summary_text": action_feedback
                or f"Ray Delgado's confirmed 28-day weight trend is {alert.pct_change:+.1f}% ({alert.baseline_weight_lb} → {alert.latest_weight_lb} lb), triggering 38 CFR § 51.160 early intervention.",
                "weight_alert": alert.model_dump(),
                "weight_svg": svg,
                "overlay": overlay.model_dump(),
                "telemetry": telemetry,
                "a2ui_messages": a2ui_messages,
            }

        # view == "binder" (Moment 05)
        resident_seed = self.store.get_resident_seed()
        binder = build_survey_binder(resident_seed, overlay)
        decisions_out = None
        if self.settings.demo_mode.upper() == "LIVE":
            summary_for_decisions = "\n".join(
                f"- [{it.status}] {it.cfr}: {it.title}" for it in binder.items
            )
            decisions_out = self.decisions.score_survey_binder(summary_for_decisions)
            telemetry.append(decisions_out["telemetry"])

        policy_data = (
            json.loads(POLICY_PATH.read_text(encoding="utf-8"))
            if include_policy_compare
            else None
        )
        a2ui_messages = build_survey_binder_surface(
            surface_id="idva_care_survey_binder",
            binder=binder,
            decisions_payload=decisions_out,
            policy_comparison=policy_data,
            chart_mode=chart_mode,
        )
        return {
            "agent": "IDVA Care Companion",
            "view": "binder",
            "summary_text": action_feedback
            or f"Assembled Ray Delgado's federal VA survey binder: {binder.status_headline} (clinician review required; never auto-certified).",
            "binder": binder.model_dump(),
            "decisions": decisions_out,
            "policy_comparison": policy_data,
            "telemetry": telemetry,
            "a2ui_messages": a2ui_messages,
        }
