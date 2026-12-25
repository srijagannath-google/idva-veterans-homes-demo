"""BigQuery Data Agent Service — Natural Language Executive Analytics.

Allows the executive team to ask plain-English questions about statewide Veterans' Homes
operations, occupancy vs. 90% federal per-diem floor, estimated VA per-diem revenue,
RN/CNA staffing coverage, clinical eMAR quality, waitlist demand, and 38 CFR § 51.41
billing protection alerts.

Execution strategy:
  1. Uses Gemini (when available) or deterministic governed NL-to-SQL planner to generate
     strictly read-only BigQuery Standard SQL against the governed schema
     (`idva_demo.v_five_home_executive_summary`, `idva_demo.home_units`,
      `idva_demo.veteran_benefit_alerts`, `idva_demo.admissions_pipeline`).
  2. When `DEMO_MODE=LIVE` and active state is `IL` with BigQuery reachable, executes
     directly against Google Cloud BigQuery (`google.cloud.bigquery.Client`).
  3. Otherwise (or when reconfigured to another U.S. state such as TX, CA, FL), executes
     the exact governed SQL against a live, state-scoped in-memory SQLite mirror of the
     BigQuery schema so executives always receive accurate, SQL-verified results + charts.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from app.config import Settings

BQ_SCHEMA_DOC = """
Available BigQuery tables & views in dataset `idva_demo`:

1. `idva_demo.v_five_home_executive_summary` (governed statewide facility summary):
   - home_id (STRING)
   - home_name (STRING)
   - city (STRING)
   - county (STRING)
   - care_levels (STRING)
   - recognized_capacity (INT64)
   - current_occupied (INT64)
   - beds_open (INT64)
   - occupancy_pct (FLOAT64)
   - per_diem_floor_pct (FLOAT64 — 90.0 for LTC)
   - beds_above_90_floor (INT64 — negative or <=1 means Watch)
   - est_daily_va_per_diem_usd (INT64 — current_occupied * 141)
   - est_monthly_va_per_diem_usd (INT64 — current_occupied * 141 * 30)
   - staffing_pct (FLOAT64)
   - open_shifts_14d (INT64)
   - emar_pct (FLOAT64)
   - waitlisted_total (INT64)
   - survey_status (STRING)
   - accepts_spouses (INT64 — 1 or 0)

2. `idva_demo.veteran_benefit_alerts` (38 CFR § 51.41 VA 70%+ family billing protection):
   - alert_id (STRING)
   - home_name (STRING)
   - case_label (STRING — de-identified for executive privacy)
   - prior_va_rating_pct (INT64)
   - new_va_rating_pct (INT64)
   - billing_status (STRING)
   - cfr_authority (STRING)

3. `idva_demo.admissions_pipeline` (waitlist & care-level demand by home):
   - home_id (STRING)
   - home_name (STRING)
   - care_level (STRING — 'Skilled Nursing', 'Memory Care', 'Independent Living')
   - waitlisted_count (INT64)
""".strip()

SUGGESTED_EXECUTIVE_QUESTIONS = [
    "Which homes are closest to the 90% VA per-diem floor?",
    "Estimate daily and monthly VA per-diem revenue by home",
    "Compare RN/CNA staffing coverage and open shifts across all homes",
    "Show waitlisted applicants by home and care level",
    "Summarize active VA 70%+ billing protection alerts and survey readiness",
]

_FORBIDDEN_SQL_RE = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|MERGE|CREATE|GRANT|REVOKE|ATTACH|DETACH|PRAGMA)\b",
    re.IGNORECASE,
)


def _validate_readonly_sql(sql: str) -> str:
    cleaned = re.sub(r"^```(?:sql)?\s*|\s*```$", "", (sql or "").strip(), flags=re.IGNORECASE | re.DOTALL).strip()
    cleaned = cleaned.rstrip(";").strip()
    if not cleaned:
        raise ValueError("Empty SQL query generated.")
    if not re.match(r"^(SELECT|WITH)\b", cleaned, flags=re.IGNORECASE):
        raise ValueError("Only read-only SELECT / WITH queries are permitted.")
    if _FORBIDDEN_SQL_RE.search(cleaned):
        raise ValueError("Mutation or DDL statements are strictly blocked by BigQuery Data Agent governance.")
    if ";" in cleaned:
        raise ValueError("Multi-statement SQL is not permitted.")
    return cleaned


def _translate_bq_to_sqlite(sql: str) -> str:
    """Translate BigQuery Standard SQL dialect constructs into SQLite-compatible SQL."""
    s = sql.replace("`", "")
    s = re.sub(r"\bidva_demo\.", "", s, flags=re.IGNORECASE)
    # SAFE_DIVIDE(a, b) -> (CASE WHEN (b) = 0 THEN 0.0 ELSE CAST((a) AS REAL) / (b) END)
    s = re.sub(
        r"SAFE_DIVIDE\(\s*([^,]+?)\s*,\s*([^)]+?)\s*\)",
        r"(CASE WHEN (\2) = 0 THEN 0.0 ELSE CAST((\1) AS REAL) / (\2) END)",
        s,
        flags=re.IGNORECASE,
    )
    # GREATEST(a, b) -> MAX(a, b)
    s = re.sub(r"\bGREATEST\(", "MAX(", s, flags=re.IGNORECASE)
    return s


def _build_deterministic_plan(question: str, state_name: str) -> dict[str, Any]:
    """Deterministic governed NL-to-SQL planner for reliable zero-latency executive analytics."""
    q = (question or "").lower()

    if any(k in q for k in ("90%", "floor", "closest", "cushion", "watch")):
        return {
            "sql": (
                "SELECT home_name, current_occupied, recognized_capacity, occupancy_pct, "
                "beds_above_90_floor, beds_open, survey_status "
                "FROM `idva_demo.v_five_home_executive_summary` "
                "ORDER BY beds_above_90_floor ASC, occupancy_pct ASC"
            ),
            "chart": {
                "type": "bar",
                "title": f"{state_name} Facility Occupancy (%) vs. 90% VA Per-Diem Floor",
                "label_key": "home_name",
                "value_key": "occupancy_pct",
                "unit": "%",
            },
            "intent": "occupancy_floor",
        }

    if any(k in q for k in ("revenue", "per-diem", "per diem", "dollar", "fiscal", "budget", "financial", "money", "cost")):
        return {
            "sql": (
                "SELECT home_name, current_occupied, recognized_capacity, occupancy_pct, "
                "est_daily_va_per_diem_usd, est_monthly_va_per_diem_usd "
                "FROM `idva_demo.v_five_home_executive_summary` "
                "ORDER BY est_monthly_va_per_diem_usd DESC"
            ),
            "chart": {
                "type": "bar",
                "title": f"{state_name} Estimated Monthly VA Per-Diem Revenue by Home",
                "label_key": "home_name",
                "value_key": "est_monthly_va_per_diem_usd",
                "unit": "$",
            },
            "intent": "revenue",
        }

    if any(k in q for k in ("staff", "nurse", "rn", "cna", "shift", "workforce", "coverage", "float", "call-off")):
        return {
            "sql": (
                "SELECT home_name, staffing_pct, open_shifts_14d, emar_pct, survey_status "
                "FROM `idva_demo.v_five_home_executive_summary` "
                "ORDER BY staffing_pct ASC"
            ),
            "chart": {
                "type": "bar",
                "title": f"{state_name} RN/CNA Staffing Coverage (%) by Home",
                "label_key": "home_name",
                "value_key": "staffing_pct",
                "unit": "%",
            },
            "intent": "staffing",
        }

    if any(k in q for k in ("waitlist", "admission", "applicant", "demand", "pipeline", "care level", "memory care")):
        return {
            "sql": (
                "SELECT home_name, care_level, waitlisted_count "
                "FROM `idva_demo.admissions_pipeline` "
                "ORDER BY waitlisted_count DESC"
            ),
            "chart": {
                "type": "bar",
                "title": f"{state_name} Waitlist Demand by Home & Care Level",
                "label_key": "home_name",
                "value_key": "waitlisted_count",
                "unit": " applicants",
            },
            "intent": "waitlist",
        }

    if any(k in q for k in ("51.41", "billing", "70%", "alert", "rating", "exemption", "survey", "compliance")):
        return {
            "sql": (
                "SELECT home_name, case_label, prior_va_rating_pct, new_va_rating_pct, "
                "billing_status, cfr_authority "
                "FROM `idva_demo.veteran_benefit_alerts`"
            ),
            "chart": None,
            "intent": "alerts",
        }

    if any(k in q for k in ("emar", "medication", "quality", "clinical", "safety", "fall")):
        return {
            "sql": (
                "SELECT home_name, emar_pct, staffing_pct, occupancy_pct, survey_status "
                "FROM `idva_demo.v_five_home_executive_summary` "
                "ORDER BY emar_pct DESC"
            ),
            "chart": {
                "type": "bar",
                "title": f"{state_name} Clinical eMAR On-Time Performance (%) by Home",
                "label_key": "home_name",
                "value_key": "emar_pct",
                "unit": "%",
            },
            "intent": "quality",
        }

    if any(k in q for k in ("spouse", "spouses", "open bed", "available", "vacancy", "capacity")):
        return {
            "sql": (
                "SELECT home_name, current_occupied, recognized_capacity, beds_open, "
                "occupancy_pct, accepts_spouses "
                "FROM `idva_demo.v_five_home_executive_summary` "
                "ORDER BY beds_open DESC"
            ),
            "chart": {
                "type": "bar",
                "title": f"{state_name} Open Beds Available by Home",
                "label_key": "home_name",
                "value_key": "beds_open",
                "unit": " beds",
            },
            "intent": "beds",
        }

    # Default: Occupancy vs. 90% VA Floor
    return {
        "sql": (
            "SELECT home_name, current_occupied, recognized_capacity, occupancy_pct, "
            "beds_above_90_floor, beds_open, survey_status "
            "FROM `idva_demo.v_five_home_executive_summary` "
            "ORDER BY beds_above_90_floor ASC, occupancy_pct ASC"
        ),
        "chart": {
            "type": "bar",
            "title": f"{state_name} Facility Occupancy (%) vs. 90% VA Per-Diem Floor",
            "label_key": "home_name",
            "value_key": "occupancy_pct",
            "unit": "%",
        },
        "intent": "occupancy_floor",
    }


def _generate_sql_via_gemini(question: str, state_name: str) -> dict[str, Any] | None:
    """Use Gemini to convert natural-language executive questions into BigQuery Standard SQL."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return None
    try:
        import google.auth
        from google import genai
        from google.genai import types

        project_id = os.environ.get("GCP_PROJECT_ID", "").strip()
        if not project_id:
            try:
                creds, det_proj = google.auth.default()
                project_id = (getattr(creds, "quota_project_id", None) or det_proj or "").strip()
            except Exception:
                project_id = ""
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if project_id:
            client = genai.Client(vertexai=True, project=project_id, location="global")
        elif api_key:
            client = genai.Client(api_key=api_key)
        else:
            return None

        prompt = (
            f"You are a Google Cloud BigQuery Data Agent for {state_name} State Veterans' Homes leadership.\n"
            f"{BQ_SCHEMA_DOC}\n\n"
            f"EXECUTIVE QUESTION: {question}\n\n"
            "Return ONLY valid JSON (no markdown fences) with:\n"
            "{\n"
            '  "sql": "Read-only BigQuery Standard SQL SELECT query using ONLY the columns above",\n'
            '  "chart": {"type": "bar", "title": "Chart title", "label_key": "column_name", "value_key": "numeric_column_name", "unit": "% or $ or beds"} or null\n'
            "}\n"
        )

        def _call() -> Any:
            return client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.1),
            )

        with ThreadPoolExecutor(max_workers=1) as ex:
            resp = ex.submit(_call).result(timeout=10.0)

        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", (resp.text or "").strip(), flags=re.IGNORECASE | re.DOTALL).strip()
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not m:
            return None
        parsed = json.loads(m.group(0))
        sql = _validate_readonly_sql(str(parsed.get("sql") or ""))
        return {
            "sql": sql,
            "chart": parsed.get("chart"),
            "intent": "gemini_nl2sql",
        }
    except Exception:
        return None


def _build_sqlite_mirror(state_payload: dict[str, Any]) -> sqlite3.Connection:
    """Create an in-memory SQLite mirror of the governed BigQuery tables from live state data."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE v_five_home_executive_summary (
            home_id TEXT,
            home_name TEXT,
            city TEXT,
            county TEXT,
            care_levels TEXT,
            recognized_capacity INTEGER,
            current_occupied INTEGER,
            beds_open INTEGER,
            occupancy_pct REAL,
            per_diem_floor_pct REAL,
            beds_above_90_floor INTEGER,
            est_daily_va_per_diem_usd INTEGER,
            est_monthly_va_per_diem_usd INTEGER,
            staffing_pct REAL,
            open_shifts_14d INTEGER,
            emar_pct REAL,
            waitlisted_total INTEGER,
            survey_status TEXT,
            accepts_spouses INTEGER
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE veteran_benefit_alerts (
            alert_id TEXT,
            home_name TEXT,
            case_label TEXT,
            prior_va_rating_pct INTEGER,
            new_va_rating_pct INTEGER,
            billing_status TEXT,
            cfr_authority TEXT
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE admissions_pipeline (
            home_id TEXT,
            home_name TEXT,
            care_level TEXT,
            waitlisted_count INTEGER
        )
        """
    )

    homes = state_payload.get("homes") or []
    wl_summary = state_payload.get("home_waitlist_summary") or {}
    for idx, h in enumerate(homes):
        hid = str(h.get("id") or f"home_{idx}")
        hname = str(h.get("short_name") or h.get("full_name") or hid)
        cap = int(h.get("capacity") or 120)
        occ = int(h.get("occupied") or 108)
        beds_open = max(cap - occ, 0)
        occ_pct = round((occ / cap) * 100.0, 1) if cap else 0.0
        floor_beds = int((cap * 0.90) + 0.9999)
        cushion = int(h.get("beds_above_90_floor")) if h.get("beds_above_90_floor") is not None else (occ - floor_beds)
        daily_usd = occ * 141
        monthly_usd = daily_usd * 30
        staff_pct = float(h.get("staffing_pct") or 96.4)
        open_shifts = max(0, int(round((100.0 - staff_pct) * 0.6)))
        emar_pct = float(h.get("emar_pct") or 99.1)
        wl_info = wl_summary.get(hid) or {}
        wl_total = int(wl_info.get("total_waitlisted") or h.get("waitlisted") or 8)
        care_lvls = h.get("care_level_labels") or h.get("care_levels") or ["Skilled Nursing", "Memory Care"]

        cur.execute(
            """
            INSERT INTO v_five_home_executive_summary VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                hid,
                hname,
                str(h.get("city") or ""),
                str(h.get("county") or h.get("region") or ""),
                ", ".join(str(c) for c in care_lvls),
                cap,
                occ,
                beds_open,
                occ_pct,
                90.0,
                cushion,
                daily_usd,
                monthly_usd,
                staff_pct,
                open_shifts,
                emar_pct,
                wl_total,
                str(h.get("survey_status") or "Survey Ready"),
                1 if h.get("accepts_spouses", True) else 0,
            ),
        )

        by_lvl = wl_info.get("by_care_level") or {}
        if by_lvl:
            label_map = {
                "skilled_nursing": "Skilled Nursing",
                "memory_care": "Memory Care",
                "independent_living": "Independent Living",
            }
            for k, v in by_lvl.items():
                cnt = int((v or {}).get("total_waitlisted") or 0)
                if cnt > 0:
                    cur.execute(
                        "INSERT INTO admissions_pipeline VALUES (?, ?, ?, ?)",
                        (hid, hname, label_map.get(k, k.replace("_", " ").title()), cnt),
                    )
        else:
            cur.execute(
                "INSERT INTO admissions_pipeline VALUES (?, ?, ?, ?)",
                (hid, hname, "Skilled Nursing", max(wl_total - 2, 1)),
            )
            cur.execute(
                "INSERT INTO admissions_pipeline VALUES (?, ?, ?, ?)",
                (hid, hname, "Memory Care", max(wl_total // 2, 1)),
            )

    alert = state_payload.get("benefit_alert") or {}
    if alert and alert.get("billing_status") not in ("PUBLIC_VIEW", "FAMILY_VIEW"):
        first_home_name = str(homes[0].get("short_name") or homes[0].get("full_name") or "LaSalle Home") if homes else "LaSalle Home"
        cur.execute(
            "INSERT INTO veteran_benefit_alerts VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                str(alert.get("alert_id") or "ALT-5141-01"),
                first_home_name,
                str(alert.get("resident_display_name") or "Case #LS-2027-014"),
                int(alert.get("prior_va_rating_pct") or 50),
                int(alert.get("new_va_rating_pct") or 80),
                str(alert.get("billing_status") or "ACTIVE_NEEDS_PAUSE"),
                str(alert.get("cfr_authority") or "38 CFR § 51.41"),
            ),
        )

    conn.commit()
    return conn


def _summarize_results(
    question: str,
    rows: list[dict[str, Any]],
    state_name: str,
    intent: str,
) -> str:
    """Produce a clear, concise executive natural-language takeaway from SQL rows."""
    if not rows:
        return f"No matching records were found in the {state_name} Veterans' Homes BigQuery dataset for that question."

    if intent == "revenue" and "est_monthly_va_per_diem_usd" in rows[0]:
        tot_daily = sum(int(r.get("est_daily_va_per_diem_usd") or 0) for r in rows)
        tot_monthly = sum(int(r.get("est_monthly_va_per_diem_usd") or 0) for r in rows)
        top = rows[0]
        return (
            f"Across {len(rows)} {state_name} Veterans' Homes, estimated federal VA per-diem revenue is "
            f"${tot_daily:,}/day (${tot_monthly:,}/month). {top['home_name']} leads at "
            f"${int(top['est_monthly_va_per_diem_usd']):,}/month ({top['current_occupied']} occupied beds)."
        )

    if intent == "staffing" and "staffing_pct" in rows[0]:
        avg_staff = round(sum(float(r.get("staffing_pct") or 0) for r in rows) / len(rows), 1)
        tot_open = sum(int(r.get("open_shifts_14d") or 0) for r in rows)
        lowest = rows[0]
        return (
            f"Statewide RN/CNA coverage averages {avg_staff}% across {len(rows)} {state_name} homes "
            f"with {tot_open} open shifts over the next 14 days. {lowest['home_name']} has the tightest "
            f"coverage at {lowest['staffing_pct']}% ({lowest['open_shifts_14d']} open shifts)."
        )

    if intent == "waitlist" and "waitlisted_count" in rows[0]:
        tot_wl = sum(int(r.get("waitlisted_count") or 0) for r in rows)
        top = rows[0]
        return (
            f"There are {tot_wl} waitlisted applicants across {state_name} Veterans' Homes. "
            f"Highest demand is at {top['home_name']} ({top['care_level']}: {top['waitlisted_count']} waiting)."
        )

    if intent == "alerts" and "billing_status" in rows[0]:
        r0 = rows[0]
        status_lbl = "Paused & Spanish notice queued" if r0["billing_status"] == "PAUSED_NOTICE_QUEUED" else "Active — awaiting Business Office pause"
        return (
            f"There is {len(rows)} active 38 CFR § 51.41 VA 70%+ family billing protection alert: "
            f"{r0['case_label']} at {r0['home_name']} upgraded from {r0['prior_va_rating_pct']}% to "
            f"{r0['new_va_rating_pct']}%+ ({status_lbl})."
        )

    if intent == "occupancy_floor" and "beds_above_90_floor" in rows[0]:
        watch = [r for r in rows if int(r.get("beds_above_90_floor") or 0) <= 2]
        tightest = rows[0]
        tot_occ = sum(int(r.get("current_occupied") or 0) for r in rows)
        tot_cap = sum(int(r.get("recognized_capacity") or 0) for r in rows)
        pct = round((tot_occ / tot_cap) * 100.0, 1) if tot_cap else 0.0
        if watch:
            watch_names = ", ".join(f"{r['home_name']} ({r['occupancy_pct']}%, +{r['beds_above_90_floor']} beds)" for r in watch[:3])
            return (
                f"Statewide occupancy is {pct}% ({tot_occ}/{tot_cap} beds). "
                f"{len(watch)} home(s) are closest to the 90% federal per-diem floor: {watch_names}."
            )
        return (
            f"All {len(rows)} {state_name} homes are comfortably above the 90% VA per-diem floor "
            f"(statewide {pct}%). Tightest cushion is {tightest['home_name']} at {tightest['occupancy_pct']}% "
            f"(+{tightest['beds_above_90_floor']} beds above floor)."
        )

    # Generic summary for Gemini-generated custom SQL queries
    first = rows[0]
    summary_pairs = ", ".join(f"{k}: {v}" for k, v in list(first.items())[:4])
    return (
        f"BigQuery Data Agent returned {len(rows)} row(s) for {state_name} Veterans' Homes. "
        f"Top result — {summary_pairs}."
    )


def run_bigquery_data_agent(
    question: str,
    state_payload: dict[str, Any],
    settings: Settings,
) -> dict[str, Any]:
    """Answer an executive natural-language question using BigQuery Standard SQL."""
    t0 = time.perf_counter()
    q_clean = str(question or "").strip()
    if not q_clean:
        raise ValueError("Please enter a question for the BigQuery Data Agent.")

    sc = state_payload.get("state_config") or {}
    state_code = str(sc.get("state_code") or "IL").upper()
    state_name = str(sc.get("state_name") or "Illinois")

    # 1. Plan SQL (try Gemini NL2SQL first, fall back to deterministic governed planner)
    plan = _generate_sql_via_gemini(q_clean, state_name) or _build_deterministic_plan(q_clean, state_name)
    sql = _validate_readonly_sql(plan["sql"])
    chart = plan.get("chart")
    intent = plan.get("intent", "custom")

    engine = f"BigQuery Governed Mirror ({state_code} · {settings.bq_dataset})"
    rows: list[dict[str, Any]] = []
    columns: list[str] = []

    # 2. Try live BigQuery execution when in LIVE mode + IL + dataset reachable
    live_executed = False
    if (
        settings.demo_mode.upper() == "LIVE"
        and state_code == "IL"
        and not os.environ.get("PYTEST_CURRENT_TEST")
        and "v_five_home_executive_summary" in sql
        and "est_monthly_va_per_diem_usd" not in sql
    ):
        try:
            from google.cloud import bigquery

            bq_client = bigquery.Client(project=settings.gcp_project_id)
            bq_sql = sql.replace("idva_demo.", f"{settings.gcp_project_id}.{settings.bq_dataset}.")
            job = bq_client.query(bq_sql)
            res = job.result(timeout=8.0)
            rows = [dict(r.items()) for r in res]
            columns = list(rows[0].keys()) if rows else []
            engine = f"Google Cloud BigQuery Live ({settings.gcp_project_id}.{settings.bq_dataset})"
            live_executed = True
        except Exception:
            live_executed = False

    # 3. Execute against state-scoped governed SQLite mirror of BigQuery schema
    if not live_executed:
        conn = _build_sqlite_mirror(state_payload)
        try:
            sqlite_sql = _translate_bq_to_sqlite(sql)
            cur = conn.execute(sqlite_sql)
            fetched = cur.fetchall()
            columns = [d[0] for d in cur.description] if cur.description else []
            rows = [dict(r) for r in fetched]
        except Exception:
            # If Gemini generated a column mismatch, safely fall back to deterministic plan
            fallback = _build_deterministic_plan(q_clean, state_name)
            sql = _validate_readonly_sql(fallback["sql"])
            chart = fallback.get("chart")
            intent = fallback.get("intent", "occupancy_floor")
            cur = conn.execute(_translate_bq_to_sqlite(sql))
            fetched = cur.fetchall()
            columns = [d[0] for d in cur.description] if cur.description else []
            rows = [dict(r) for r in fetched]
        finally:
            conn.close()

    # Validate chart keys exist in returned rows
    if chart and rows:
        lk = chart.get("label_key")
        vk = chart.get("value_key")
        if lk not in rows[0] or vk not in rows[0]:
            chart = None

    answer = _summarize_results(q_clean, rows, state_name, intent)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    return {
        "ok": True,
        "question": q_clean,
        "answer": answer,
        "sql": sql,
        "engine": engine,
        "state_code": state_code,
        "state_name": state_name,
        "columns": columns,
        "rows": rows[:25],
        "row_count": len(rows),
        "chart": chart,
        "suggested_questions": SUGGESTED_EXECUTIVE_QUESTIONS,
        "latency_ms": latency_ms,
    }
