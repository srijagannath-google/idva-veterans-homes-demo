"""A2UI v0.9 flat adjacency-list, catalog ID, and Vega-Lite PNG/SVG verification tests."""

from __future__ import annotations

from pathlib import Path

from app.agents.a2ui_builder import A2UI_V09_EXTENSION_URI, GE_COMPOSITE_CATALOG_ID
from app.agents.care_companion_agent import CareCompanionAgent
from app.agents.chart_specs import (
    build_occupancy_vegalite_spec,
    build_staffing_coverage_vegalite_spec,
    build_weight_trend_vegalite_spec,
    render_vegalite_to_png,
    render_vegalite_to_svg,
)
from app.agents.executive_agent import ExecutiveAgent
from app.config import Settings
from app.services.rules_engine import evaluate_weight_loss_30d
from app.services.store_service import SQLiteStateStore
from scripts.verify_a2ui_catalog import validate_surface_messages


def _make_agents(tmp_path: Path) -> tuple[ExecutiveAgent, CareCompanionAgent, SQLiteStateStore]:
    settings = Settings(
        DEMO_MODE="REPLAY",
        OFFLINE_SQLITE_PATH=str(tmp_path / "a2ui_test.db"),
        CAPTURES_DIR=str(tmp_path / "captures"),
    )
    store = SQLiteStateStore(settings.offline_sqlite_path, settings.demo_story_now)
    return ExecutiveAgent(settings, store), CareCompanionAgent(settings, store), store


def test_agent_cards_declare_a2ui_v09_and_composite_catalog(tmp_path: Path) -> None:
    exec_agent, care_agent, _ = _make_agents(tmp_path)
    for card in (exec_agent.get_agent_card(), care_agent.get_agent_card()):
        exts = card["capabilities"]["extensions"]
        assert any(e["uri"] == A2UI_V09_EXTENSION_URI for e in exts)
        a2ui_ext = next(e for e in exts if e["uri"] == A2UI_V09_EXTENSION_URI)
        assert GE_COMPOSITE_CATALOG_ID in a2ui_ext["params"]["supportedCatalogIds"]
        assert len(card["starterPrompts"]) >= 3


def test_all_surfaces_pass_flat_adjacency_and_badge_validation(tmp_path: Path) -> None:
    exec_agent, care_agent, _ = _make_agents(tmp_path)

    assert validate_surface_messages(exec_agent.handle_request()["a2ui_messages"]) == []
    assert (
        validate_surface_messages(
            exec_agent.handle_request(client_extensions=["standard_catalog"])["a2ui_messages"]
        )
        == []
    )
    assert (
        validate_surface_messages(
            care_agent.handle_request(view_override="intake")["a2ui_messages"],
            require_newest_badge=True,
        )
        == []
    )
    assert (
        validate_surface_messages(
            care_agent.handle_request(view_override="weight")["a2ui_messages"]
        )
        == []
    )
    assert (
        validate_surface_messages(
            care_agent.handle_request(view_override="binder", prompt_text="compare manteno")[
                "a2ui_messages"
            ],
            require_newest_badge=True,
        )
        == []
    )


def test_vegalite_charts_render_real_png_and_svg_bytes(tmp_path: Path) -> None:
    _, _, store = _make_agents(tmp_path)
    metrics = store.get_home_metrics()
    weights = store.get_weight_history()
    wt_alert = evaluate_weight_loss_30d(weights, store.story_now)

    for spec in (
        build_occupancy_vegalite_spec(metrics),
        build_staffing_coverage_vegalite_spec(metrics),
        build_weight_trend_vegalite_spec(weights, wt_alert),
    ):
        png = render_vegalite_to_png(spec, scale=2.0)
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        assert len(png) > 5000
        svg = render_vegalite_to_svg(spec)
        assert "<svg" in svg and "</svg>" in svg
