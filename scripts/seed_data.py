"""Seed immutable BigQuery baseline tables, GCS fixtures, and initial Firestore/SQLite state."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from app.services.store_service import SQLiteStateStore

ROOT = Path(__file__).resolve().parent.parent
SEED_JSON = ROOT / "fixtures" / "synthetic_homes_seed.json"
BQ_SCHEMA = ROOT / "infra" / "bq_schema.sql"
GENERATED_DIR = ROOT / "fixtures" / "generated"


def seed_offline_sqlite() -> None:
    settings = get_settings()
    store = SQLiteStateStore(settings.offline_sqlite_path, settings.demo_story_now)
    store.reset_state()
    print(f"Seeded offline SQLite state at {settings.offline_sqlite_path} (story_now={settings.demo_story_now})")


def seed_gcp() -> None:
    from google.cloud import bigquery, firestore, storage

    settings = get_settings()
    seed = json.loads(SEED_JSON.read_text())
    story_now = datetime.fromisoformat(settings.demo_story_now)

    # 1. BigQuery schema + deterministic baseline rows
    bq = bigquery.Client(project=settings.gcp_project_id, location=settings.gcp_region)
    sql = BQ_SCHEMA.read_text().replace("idva_demo.", f"{settings.bq_dataset}.")
    for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
        bq.query(stmt).result()

    # Load home_units (WRITE_TRUNCATE for idempotent seeding)
    units_table = f"{settings.gcp_project_id}.{settings.bq_dataset}.home_units"
    bq.load_table_from_json(
        seed["home_units"],
        units_table,
        job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE"),
    ).result()

    # Load veteran_benefit_alerts
    alerts_table = f"{settings.gcp_project_id}.{settings.bq_dataset}.veteran_benefit_alerts"
    bq.load_table_from_json(
        [seed["benefit_alert"]],
        alerts_table,
        job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE"),
    ).result()

    # Load resident_weight_history pinned relative to DEMO_STORY_NOW
    weight_rows = [
        {
            "resident_id": seed["resident"]["resident_id"],
            "recorded_at": (story_now - timedelta(days=w["days_ago"])).isoformat(),
            "weight_lb": w["weight_lb"],
            "recorded_by_role": w["recorded_by"],
            "reweigh_confirmed": w["reweigh_confirmed"],
        }
        for w in seed["resident"]["weight_history_offsets_days"]
    ]
    weights_table = f"{settings.gcp_project_id}.{settings.bq_dataset}.resident_weight_history"
    bq.load_table_from_json(
        weight_rows,
        weights_table,
        job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE"),
    ).result()
    print(f"Seeded BigQuery dataset {settings.gcp_project_id}.{settings.bq_dataset}")

    # 2. Upload generated fixtures to GCS bucket
    gcs = storage.Client(project=settings.gcp_project_id)
    bucket = gcs.bucket(settings.gcs_fixtures_bucket)
    if GENERATED_DIR.exists():
        for fp in GENERATED_DIR.iterdir():
            if fp.is_file():
                blob = bucket.blob(f"fixtures/{fp.name}")
                blob.upload_from_filename(str(fp))
                print(f"Uploaded gs://{settings.gcs_fixtures_bucket}/fixtures/{fp.name}")

    # 3. Reset Firestore live overlay state
    fs = firestore.Client(project=settings.gcp_project_id, database=settings.firestore_database)
    fs.collection("demo_state").document("ray_delgado").set(
        {
            "resident_id": seed["resident"]["resident_id"],
            "story_now": settings.demo_story_now,
            "intake_med_confirmed": False,
            "know_me_reviewer_approved": False,
            "know_me_family_approved": False,
            "sbar_signed": False,
            "provider_notified_name": "",
            "provider_notified_time": "",
            "rn_assessment": "",
            "rn_recommendation": "",
            "family_call_logged": False,
            "family_call_logged_at": "",
            "carmen_bill_status": "ACTIVE_NEEDS_PAUSE",
            "spanish_notice_queued": False,
        }
    )
    print("Seeded Firestore demo_state/ray_delgado.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline-only", action="store_true", help="Seed local SQLite replay DB only")
    args = parser.parse_args()
    seed_offline_sqlite()
    if not args.offline_only:
        seed_gcp()


if __name__ == "__main__":
    main()
