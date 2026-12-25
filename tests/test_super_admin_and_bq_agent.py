"""Tests for Super Admin-only Multi-State Configuration, State Document/Logo Upload,
Portal Theme Reconfiguration, and Executive BigQuery Data Agent.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from app.main_studio import app as studio_app
from app.services.bq_data_agent_service import _validate_readonly_sql
from app.services.state_config_service import _custom_path, set_active_state_code


def test_super_admin_only_state_config_rbac() -> None:
    """Verify non-Super-Admin users cannot access state_config screen or mutate state configuration."""
    client = TestClient(studio_app)
    set_active_state_code("IL")

    # 1. Public guest cannot mutate state config
    r_pub = client.post("/api/config/state", json={"state_code": "TX"})
    assert r_pub.status_code == 403

    # 2. Executive Director cannot mutate state config or preview Super Admin config
    client.post("/api/valorcare/auth/switch", json={"profile_id": "exec_prince"})
    st_exec = client.get("/api/valorcare/state").json()
    assert "state_config" not in st_exec["auth_session"]["active_profile"]["allowed_screens"]
    assert client.post("/api/config/state", json={"state_code": "TX"}).status_code == 403
    assert client.post("/api/config/state/discover", json={"state_code": "TX"}).status_code == 403
    assert client.get("/api/config/state/preview/TX").status_code == 403

    # 3. Nurse cannot mutate state config
    client.post("/api/valorcare/auth/switch", json={"profile_id": "nurse_alvarez"})
    assert client.post("/api/config/state", json={"state_code": "CA"}).status_code == 403


def test_super_admin_document_upload_discovery_and_portal_reconfiguration() -> None:
    """Verify Super Admin can upload state docs & custom logo, discover branding, and reconfigure portal."""
    client = TestClient(studio_app)
    set_active_state_code("IL")
    tx_custom = _custom_path("TX")
    if tx_custom.exists():
        tx_custom.unlink()

    try:
        sw = client.post("/api/valorcare/auth/switch", json={"profile_id": "super_admin"})
        assert sw.status_code == 200
        sw_state = sw.json()["state"]
        assert len(sw_state["available_states"]) == 50
        assert sw_state["state_config"]["state_code"] == "IL"
        prof = sw_state["auth_session"]["active_profile"]
        assert prof["role_group"] == "super_admin"
        assert prof["default_screen"] == "state_config"
        assert "state_config" in prof["allowed_screens"]

        # Preview TX
        prev = client.get("/api/config/state/preview/TX")
        assert prev.status_code == 200
        assert prev.json()["state_config"]["state_code"] == "TX"
        assert prev.json()["state_config"]["theme"]["primary"] == "#002868"

        # Upload a state policy/branding doc with custom colors
        policy_bytes = b"Texas Veterans Land Board Official Branding Guide\nPrimary: #0B2545\nAccent: #B22234\n"
        up_doc = client.post(
            "/api/config/state/documents",
            data={"state_code": "TX", "doc_role": "branding"},
            files={"file": ("tx_branding_guide.txt", policy_bytes, "text/plain")},
        )
        assert up_doc.status_code == 200
        doc_id = up_doc.json()["document"]["id"]
        assert up_doc.json()["document"]["filename"] == "tx_branding_guide.txt"

        # Upload a custom SVG state logo
        svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40"><rect width="120" height="40" fill="#002868"/></svg>'
        up_logo = client.post(
            "/api/config/state/documents",
            data={"state_code": "TX", "doc_role": "logo"},
            files={"file": ("tx_official_logo.svg", svg_bytes, "image/svg+xml")},
        )
        assert up_logo.status_code == 200
        logo_id = up_logo.json()["document"]["id"]
        logo_url = up_logo.json()["document"]["url"]
        assert up_logo.json()["state_config"]["theme"]["logo_url"] == logo_url

        # Verify uploaded logo asset is served cleanly
        asset_resp = client.get(logo_url)
        assert asset_resp.status_code == 200
        assert b"<svg" in asset_resp.content

        # Run AI Discover & Reconfigure for TX
        disc = client.post(
            "/api/config/state/discover",
            json={
                "state_code": "TX",
                "custom_info": {
                    "tagline": "Lone Star Care for Texas Veterans",
                    "admin_notes": "Prioritize Texas State Veterans Homes branding.",
                },
            },
        )
        assert disc.status_code == 200
        cfg = disc.json()["state_config"]
        assert cfg["state_code"] == "TX"
        assert cfg["theme"]["tagline"] == "Lone Star Care for Texas Veterans"
        assert cfg["theme"]["logo_url"] == logo_url

        # Switch to Executive Director and verify the ENTIRE portal stays reconfigured to TX!
        client.post("/api/valorcare/auth/switch", json={"profile_id": "exec_prince"})
        exec_state = client.get("/api/valorcare/state").json()
        assert exec_state["state_config"]["state_code"] == "TX"
        assert len(exec_state["homes"]) >= 5

        # Clean up uploaded test docs as Super Admin
        client.post("/api/valorcare/auth/switch", json={"profile_id": "super_admin"})
        assert client.delete(f"/api/config/state/documents/{doc_id}?state_code=TX").status_code == 200
        assert client.delete(f"/api/config/state/documents/{logo_id}?state_code=TX").status_code == 200
    finally:
        if tx_custom.exists():
            tx_custom.unlink()
        set_active_state_code("IL")


def test_executive_bigquery_data_agent_and_sql_guardrails() -> None:
    """Verify Executive BigQuery Data Agent answers NL queries accurately and blocks unsafe SQL."""
    # SQL guardrails
    assert _validate_readonly_sql("SELECT * FROM `idva_demo.v_five_home_executive_summary`;").startswith("SELECT")
    with pytest.raises(ValueError):
        _validate_readonly_sql("DROP TABLE idva_demo.home_units")
    with pytest.raises(ValueError):
        _validate_readonly_sql("DELETE FROM idva_demo.home_units WHERE 1=1")

    client = TestClient(studio_app)
    set_active_state_code("IL")

    # Public guest & nurse are blocked from executive BigQuery Data Agent
    assert client.post("/api/valorcare/executive/bq-agent", json={"question": "Show revenue"}).status_code == 403
    client.post("/api/valorcare/auth/switch", json={"profile_id": "nurse_alvarez"})
    assert client.post("/api/valorcare/executive/bq-agent", json={"question": "Show revenue"}).status_code == 403

    # Executive Director queries BigQuery Data Agent in plain natural language
    client.post("/api/valorcare/auth/switch", json={"profile_id": "exec_prince"})

    q1 = client.post(
        "/api/valorcare/executive/bq-agent",
        json={"question": "Estimate daily and monthly VA per-diem revenue by home"},
    )
    assert q1.status_code == 200
    b1 = q1.json()
    assert b1["ok"] is True
    assert "SELECT" in b1["sql"].upper()
    assert b1["row_count"] >= 5
    assert "$" in b1["answer"]
    assert b1["chart"]["value_key"] == "est_monthly_va_per_diem_usd"

    q2 = client.post(
        "/api/valorcare/executive/bq-agent",
        json={"question": "Which homes are closest to the 90% VA per-diem floor?"},
    )
    assert q2.status_code == 200
    b2 = q2.json()
    assert b2["ok"] is True
    assert b2["row_count"] >= 5
    assert "90%" in b2["answer"]

    q3 = client.post(
        "/api/valorcare/executive/bq-agent",
        json={"question": "Compare RN/CNA staffing coverage and open shifts across all homes"},
    )
    assert q3.status_code == 200
    b3 = q3.json()
    assert b3["ok"] is True
    assert "staffing_pct" in b3["columns"]

    q4 = client.post(
        "/api/valorcare/executive/bq-agent",
        json={"question": "Show waitlisted applicants by home and care level"},
    )
    assert q4.status_code == 200
    b4 = q4.json()
    assert b4["ok"] is True
    assert "waitlisted_count" in b4["columns"]
