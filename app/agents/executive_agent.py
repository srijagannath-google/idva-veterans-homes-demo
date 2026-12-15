"""A2A Agent #1: IDVA Five-Home Executive (Moment 06 BI Dashboard + Role Simulator + § 51.41)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from app.agents.a2ui_builder import (
    build_agent_card,
    build_executive_dashboard_surface,
    resolve_catalog_mode,
)
from app.agents.chart_specs import (
    build_occupancy_vegalite_spec,
    build_staffing_coverage_vegalite_spec,
    render_vegalite_to_png,
    render_vegalite_to_svg,
)
from app.config import Settings
from app.models import RoleType
from app.services.docai_service import DocAIService
from app.services.rules_engine import evaluate_rbac_policy
from app.services.store_service import StateStore

EXECUTIVE_STARTER_PROMPTS = [
    "Show today's five-home executive dashboard across LaSalle, Quincy, Manteno, Anna, and Chicago",
    "Switch to Business Office view and check Ray Delgado's VA rating alert",
    "Filter to Quincy and show long-term care vs. domiciliary occupancy",
]


class ExecutiveAgent:
    """Serves Gemini Enterprise A2A requests for Illinois Veterans' Homes leadership."""

    def __init__(self, settings: Settings, store: StateStore) -> None:
        self.settings = settings
        self.store = store
        self.docai = DocAIService(settings)

    def get_agent_card(self) -> dict[str, Any]:
        base = self.settings.a2a_base_url.rstrip("/")
        return build_agent_card(
            name="IDVA Five-Home Executive",
            description=(
                "Five-home operational dashboard for Illinois Veterans' Homes leadership "
                "(LaSalle, Quincy, Manteno, Anna, Chicago): 90% federal per-diem floor, "
                "14-day staffing coverage with k>=5 rural privacy suppression, Role Boundary "
                "Simulator, and 38 CFR § 51.41 family billing protection."
            ),
            url=f"{base}/a2a/executive",
            skills=[
                {
                    "id": "five_home_dashboard",
                    "name": "Five-Home Operational Dashboard",
                    "description": "Renders interactive A2UI v0.9 occupancy, staffing, and § 51.41 alerts across all five Illinois Veterans' Homes.",
                    "tags": ["occupancy", "staffing", "per-diem", "38-cfr-51", "a2ui"],
                    "examples": EXECUTIVE_STARTER_PROMPTS,
                },
                {
                    "id": "business_office_5141",
                    "name": "38 CFR § 51.41 Family Billing Protection",
                    "description": "Pauses family maintenance charge and queues Spanish review notice under Business Office RBAC.",
                    "tags": ["billing", "rbac", "va-rating", "spanish"],
                },
            ],
            starter_prompts=EXECUTIVE_STARTER_PROMPTS,
        )

    def handle_request(
        self,
        prompt_text: str = "",
        action_event: dict[str, Any] | None = None,
        client_extensions: list[str] | None = None,
        role: RoleType = "DIRECTOR",
        home_filter: str = "all",
        render_material_png: bool = True,
    ) -> dict[str, Any]:
        """Process a natural-language prompt or A2UI action event and return A2UI v0.9 payload."""
        lower = (prompt_text or "").lower()
        active_role: RoleType = role
        active_home = home_filter
        action_feedback = ""

        # Parse natural-language prompt shortcuts
        if "business office" in lower or "billing" in lower or "51.41" in lower:
            active_role = "BUSINESS_OFFICE"
        elif "don" in lower or "director of nursing" in lower or "clinical" in lower:
            active_role = "DON"

        for candidate in ("lasalle", "quincy", "manteno", "anna", "chicago"):
            if candidate in lower:
                active_home = candidate
                break

        # Handle explicit A2UI action events
        if action_event:
            ev_name = str(action_event.get("name", ""))
            ctx = action_event.get("context") or {}
            if ev_name == "switch_role":
                req_role = str(ctx.get("role", "DIRECTOR")).upper()
                if req_role in ("DIRECTOR", "DON", "BUSINESS_OFFICE"):
                    active_role = req_role  # type: ignore[assignment]
                    action_feedback = f"Switched active role boundary to {active_role}."
            elif ev_name == "filter_home":
                active_home = str(ctx.get("home", "all")).lower()
                action_feedback = f"Filtered five-home dashboard to '{active_home}'."
            elif ev_name == "pause_carmen_bill":
                req_role = str(ctx.get("role", active_role)).upper()
                if req_role in ("DIRECTOR", "DON", "BUSINESS_OFFICE"):
                    active_role = req_role  # type: ignore[assignment]
                rbac_check = evaluate_rbac_policy(active_role)
                if not rbac_check.can_pause_family_bill:
                    action_feedback = (
                        f"RBAC BLOCKED: Role '{active_role}' cannot mutate family billing records. "
                        "Switch to Business Office role."
                    )
                else:
                    self.store.update_overlay(
                        {
                            "carmen_bill_status": "PAUSED_NOTICE_QUEUED",
                            "spanish_notice_queued": True,
                        }
                    )
                    action_feedback = (
                        "Paused Carmen Delgado's monthly family maintenance charge under 38 CFR § 51.41 "
                        "and queued Spanish notification letter for Business Office human review."
                    )

        rbac = evaluate_rbac_policy(active_role)
        overlay = self.store.get_overlay()
        with ThreadPoolExecutor(max_workers=2) as pool:
            metrics_fut = pool.submit(self.store.get_home_metrics, active_home, overlay)
            alert_fut = pool.submit(self.store.get_benefit_alert, overlay)
            metrics = metrics_fut.result()
            benefit_alert = alert_fut.result()

        occ_spec = build_occupancy_vegalite_spec(metrics)
        staff_spec = build_staffing_coverage_vegalite_spec(metrics)
        occ_svg = render_vegalite_to_svg(occ_spec)
        staff_svg = render_vegalite_to_svg(staff_spec)

        chart_mode = resolve_catalog_mode(self.settings.a2ui_chart_mode, client_extensions)
        occ_png_url: str | None = None
        staff_png_url: str | None = None
        if render_material_png and chart_mode == "material_png":
            occ_png_url = self.docai.upload_and_sign_png(
                f"charts/occupancy_{active_home}.png", render_vegalite_to_png(occ_spec)
            )
            staff_png_url = self.docai.upload_and_sign_png(
                f"charts/staffing_{active_home}.png", render_vegalite_to_png(staff_spec)
            )

        a2ui_messages = build_executive_dashboard_surface(
            surface_id="idva_five_home_executive",
            metrics=metrics,
            benefit_alert=benefit_alert,
            rbac=rbac,
            selected_home=active_home,
            occupancy_spec=occ_spec,
            staffing_spec=staff_spec,
            chart_mode=chart_mode,
            occupancy_png_url=occ_png_url,
            staffing_png_url=staff_png_url,
            occupancy_svg=occ_svg,
            staffing_svg=staff_svg,
        )

        summary_text = (
            action_feedback
            or (
                f"Loaded Illinois Veterans' Homes Five-Home Executive view ({active_role} role, "
                f"filter='{active_home}'). All LTC homes remain above the 90% federal per-diem floor "
                "with Quincy LTC (210) and Domiciliary (88) separated, Anna small-cell privacy (k>=5) "
                "enforced, and 1 active 38 CFR § 51.41 alert at LaSalle."
            )
        )
        return {
            "agent": "IDVA Five-Home Executive",
            "summary_text": summary_text,
            "role": active_role,
            "home_filter": active_home,
            "chart_mode": chart_mode,
            "rbac": rbac.model_dump(),
            "homes": [m.model_dump() for m in metrics],
            "benefit_alert": benefit_alert,
            "occupancy_svg": occ_svg,
            "staffing_svg": staff_svg,
            "a2ui_messages": a2ui_messages,
        }
