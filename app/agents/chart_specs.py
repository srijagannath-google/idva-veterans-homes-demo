"""Governed Vega-Lite v5 chart specs & 2x retina PNG / SVG renderer (`vl-convert-python`).

Every chart follows Google Cloud Cloudstyle 2.0 accessibility colors and embeds exact
regulatory thresholds (90% federal per-diem floor, Quincy LTC vs Domiciliary split,
Anna k>=5 privacy suppression note, and Ray's -5.0% 30-day weight rule).
"""

from __future__ import annotations

from typing import Any

import vl_convert as vlc

from app.models import HomeUnitMetric, WeightAlertResult

CLOUD_BLUE = "#1A73E8"
CLOUD_TEAL = "#137333"
CLOUD_AMBER = "#E37400"
CLOUD_RED = "#D93025"
CLOUD_SLATE = "#5F6368"


def build_occupancy_vegalite_spec(metrics: list[HomeUnitMetric]) -> dict[str, Any]:
    """Vega-Lite v5 spec: Occupancy % vs. 90% Federal Per-Diem Floor (with Quincy LTC/Dom split)."""
    values = [
        {
            "home": m.home_name,
            "occupancy_pct": m.occupancy_pct,
            "occupied": m.current_occupied,
            "capacity": m.recognized_capacity,
            "care_track": m.care_track,
            "floor_pct": m.per_diem_floor_pct,
            "status": m.absence_rule_status,
            "color": (
                CLOUD_BLUE
                if m.care_track == "LTC" and m.occupancy_pct >= 90.0
                else (CLOUD_TEAL if m.care_track == "DOMICILIARY" else CLOUD_AMBER)
            ),
        }
        for m in metrics
    ]
    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {
            "text": "Five-Home Occupancy vs. 90% Federal Per-Diem Floor",
            "subtitle": "38 CFR § 51.40 / § 51.43 · Quincy LTC (210) & Domiciliary (88) separated · 100% Synthetic",
            "anchor": "start",
            "fontSize": 14,
            "subtitleFontSize": 11,
            "subtitleColor": CLOUD_SLATE,
        },
        "width": 520,
        "height": 230,
        "background": "#FFFFFF",
        "data": {"values": values},
        "layer": [
            {
                "mark": {"type": "bar", "cornerRadiusEnd": 4, "height": 24},
                "encoding": {
                    "y": {
                        "field": "home",
                        "type": "nominal",
                        "sort": None,
                        "axis": {"title": None, "labelFontSize": 12, "labelLimit": 150},
                    },
                    "x": {
                        "field": "occupancy_pct",
                        "type": "quantitative",
                        "scale": {"domain": [0, 100]},
                        "axis": {"title": "Occupancy (%)", "format": ".0f"},
                    },
                    "color": {"field": "color", "type": "nominal", "scale": None},
                    "tooltip": [
                        {"field": "home", "title": "Home / Track"},
                        {"field": "occupied", "title": "Occupied Beds"},
                        {"field": "capacity", "title": "Recognized Capacity"},
                        {"field": "occupancy_pct", "title": "Occupancy %"},
                        {"field": "status", "title": "Federal Rule Status"},
                    ],
                },
            },
            {
                "mark": {"type": "text", "align": "left", "dx": 6, "fontSize": 11, "fontWeight": "bold"},
                "encoding": {
                    "y": {"field": "home", "type": "nominal", "sort": None},
                    "x": {"field": "occupancy_pct", "type": "quantitative"},
                    "text": {"field": "occupancy_pct", "type": "quantitative", "format": ".1f"},
                },
            },
            {
                "mark": {"type": "rule", "color": CLOUD_RED, "strokeDash": [6, 4], "strokeWidth": 2},
                "encoding": {"x": {"datum": 90}},
            },
        ],
    }


def build_staffing_coverage_vegalite_spec(metrics: list[HomeUnitMetric]) -> dict[str, Any]:
    """Vega-Lite v5 spec: 14-Day Shift Coverage & Open Shifts (noting Anna k>=5 suppression)."""
    values = [
        {
            "home": m.home_name + (" (k<5)" if m.cell_suppressed_k5 else ""),
            "coverage_pct": m.shift_coverage_pct,
            "baseline_pct": 85.0,
            "open_shifts": m.open_shifts_14d,
            "label": f"{m.shift_coverage_pct:.1f}% ({m.open_shifts_14d} open)",
            "scheduled": m.scheduled_shifts_14d,
            "required": m.required_shifts_14d,
            "k5_note": "Suppressed (<5 staff)" if m.cell_suppressed_k5 else f"{m.call_off_rate_suppressed}% call-off",
            "color": CLOUD_TEAL if m.shift_coverage_pct >= 98.5 else CLOUD_AMBER,
        }
        for m in metrics
    ]
    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {
            "text": "14-Day Nursing & Aide Shift Coverage",
            "subtitle": "Small-cell privacy enforced (k >= 5 suppresses rural Anna shift-level call-off rate) · 100% Synthetic",
            "anchor": "start",
            "fontSize": 14,
            "subtitleFontSize": 11,
            "subtitleColor": CLOUD_SLATE,
        },
        "width": 520,
        "height": 230,
        "background": "#FFFFFF",
        "data": {"values": values},
        "layer": [
            {
                "mark": {"type": "bar", "cornerRadiusEnd": 4, "height": 24, "clip": True},
                "encoding": {
                    "y": {
                        "field": "home",
                        "type": "nominal",
                        "sort": None,
                        "axis": {"title": None, "labelFontSize": 12, "labelLimit": 160},
                    },
                    "x": {
                        "field": "baseline_pct",
                        "type": "quantitative",
                        "scale": {"domain": [85, 105]},
                        "axis": {"title": "14-Day Scheduled Coverage (%)", "values": [85, 90, 95, 100]},
                    },
                    "x2": {"field": "coverage_pct"},
                    "color": {"field": "color", "type": "nominal", "scale": None},
                    "tooltip": [
                        {"field": "home", "title": "Home"},
                        {"field": "coverage_pct", "title": "Coverage %"},
                        {"field": "open_shifts", "title": "Open Shifts (14d)"},
                        {"field": "k5_note", "title": "Privacy / Call-off"},
                    ],
                },
            },
            {
                "mark": {"type": "text", "align": "left", "dx": 5, "fontSize": 10.5, "fontWeight": "bold"},
                "encoding": {
                    "y": {"field": "home", "type": "nominal", "sort": None},
                    "x": {"field": "coverage_pct", "type": "quantitative"},
                    "text": {"field": "label", "type": "nominal"},
                },
            },
        ],
    }


def build_weight_trend_vegalite_spec(
    weight_history: list[dict[str, Any]],
    alert: WeightAlertResult,
) -> dict[str, Any]:
    """Vega-Lite v5 spec: Ray Delgado 28-day weight trend against -5.0% clinical threshold."""
    threshold_lb = round(alert.baseline_weight_lb * 0.95, 1) if alert.baseline_weight_lb else 161.5
    values = [
        {
            "date": row.get("date_label", str(row["recorded_at"])[:10]),
            "weight_lb": float(row["weight_lb"]),
            "recorded_by": row.get("recorded_by", "CNA / Aide"),
            "reweigh": "Confirmed" if row.get("reweigh_confirmed") else "Pending",
        }
        for row in weight_history
    ]
    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {
            "text": f"Ray Delgado — 28-Day Weight Trend ({alert.pct_change:+.1f}%, {alert.delta_lb:+.1f} lb)",
            "subtitle": (
                f"38 CFR § 51.160 / MDS 3.0 Section K (-5.0% threshold = {threshold_lb} lb · "
                f"Re-weigh {'CONFIRMED' if alert.reweigh_confirmed else 'PENDING'}) · 100% Synthetic"
            ),
            "anchor": "start",
            "fontSize": 14,
            "subtitleFontSize": 11,
            "subtitleColor": CLOUD_SLATE,
        },
        "width": 520,
        "height": 220,
        "background": "#FFFFFF",
        "data": {"values": values},
        "layer": [
            {
                "mark": {"type": "line", "color": CLOUD_BLUE, "strokeWidth": 3, "point": {"size": 85, "filled": True}},
                "encoding": {
                    "x": {"field": "date", "type": "ordinal", "sort": None, "axis": {"title": "Date (Anchored to Story Clock)"}},
                    "y": {
                        "field": "weight_lb",
                        "type": "quantitative",
                        "scale": {"domain": [155, 174]},
                        "axis": {"title": "Weight (lb)"},
                    },
                    "tooltip": [
                        {"field": "date", "title": "Date"},
                        {"field": "weight_lb", "title": "Weight (lb)"},
                        {"field": "recorded_by", "title": "Recorded By"},
                        {"field": "reweigh", "title": "Re-weigh Status"},
                    ],
                },
            },
            {
                "mark": {"type": "rule", "color": CLOUD_RED, "strokeDash": [6, 4], "strokeWidth": 2},
                "encoding": {"y": {"datum": threshold_lb}},
            },
            {
                "mark": {"type": "text", "align": "center", "dy": -12, "fontSize": 11, "fontWeight": "bold"},
                "encoding": {
                    "x": {"field": "date", "type": "ordinal", "sort": None},
                    "y": {"field": "weight_lb", "type": "quantitative"},
                    "text": {"field": "weight_lb", "type": "quantitative", "format": ".1f"},
                },
            },
        ],
    }


def render_vegalite_to_png(spec: dict[str, Any], scale: float = 2.0) -> bytes:
    """Render Vega-Lite v5 JSON spec to 2x retina PNG bytes via local Rust `vl-convert-python`."""
    return bytes(vlc.vegalite_to_png(vl_spec=spec, scale=scale))


def render_vegalite_to_svg(spec: dict[str, Any]) -> str:
    """Render Vega-Lite v5 JSON spec to standalone inline SVG (zero CDN calls offline)."""
    return str(vlc.vegalite_to_svg(vl_spec=spec))
