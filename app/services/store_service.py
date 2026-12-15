"""Unified StateStore abstraction: LIVE (Firestore + BigQuery) and OFFLINE REPLAY (SQLite).

Both implementations share identical deterministic methods and explicit `story_now` clock
parameterization so the presenter's laptop offline mode behaves identically to Cloud Run
with zero local Docker requirement.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from app.config import DEMO_ROOT, Settings
from app.models import HomeUnitMetric, ResidentOverlayState
from app.services.rules_engine import compute_home_metrics

SEED_PATH = DEMO_ROOT / "fixtures" / "synthetic_homes_seed.json"


def load_seed_data() -> dict[str, Any]:
    """Load immutable synthetic baseline fixture data."""
    return json.loads(SEED_PATH.read_text(encoding="utf-8"))


def _default_overlay(seed: dict[str, Any], story_now: str) -> ResidentOverlayState:
    return ResidentOverlayState(
        resident_id=seed["resident"]["resident_id"],
        story_now=story_now,
        know_me_card=dict(seed["resident"]["know_me_defaults"]),
    )


class StateStore(ABC):
    """Abstract cross-tab state store shared by A2A agents and Voice Studio."""

    @abstractmethod
    def get_overlay(self) -> ResidentOverlayState:
        """Return current mutable workflow overlay for Ray & Carmen Delgado."""

    @abstractmethod
    def update_overlay(self, patch: dict[str, Any]) -> ResidentOverlayState:
        """Atomically patch and return updated workflow overlay."""

    @abstractmethod
    def get_home_metrics(
        self,
        home_filter: str | None = None,
        overlay: ResidentOverlayState | None = None,
    ) -> list[HomeUnitMetric]:
        """Return governed five-home operational metrics (with Quincy split & Anna k>=5)."""

    @abstractmethod
    def get_benefit_alert(self, overlay: ResidentOverlayState | None = None) -> dict[str, Any]:
        """Return Ray's 38 CFR § 51.41 VA rating billing-protection alert with live status."""

    @abstractmethod
    def get_weight_history(self) -> list[dict[str, Any]]:
        """Return Ray's 30-day weight series anchored to story_now."""

    @abstractmethod
    def get_resident_seed(self) -> dict[str, Any]:
        """Return synthetic resident profile, eMAR 24h, vitals 24h, and survey items."""

    @abstractmethod
    def reset_state(self) -> ResidentOverlayState:
        """Reset all mutable live demo overlay fields cleanly to Moment 01 baseline."""


class SQLiteStateStore(StateStore):
    """Zero-Docker local SQLite state store for macOS offline replay and automated tests."""

    def __init__(self, db_path: str | Path, story_now: str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.story_now = story_now
        self._seed = load_seed_data()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS demo_overlay (
                    resident_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur = conn.execute(
                "SELECT payload_json FROM demo_overlay WHERE resident_id = ?",
                (self._seed["resident"]["resident_id"],),
            )
            if cur.fetchone() is None:
                default = _default_overlay(self._seed, self.story_now)
                conn.execute(
                    "INSERT INTO demo_overlay (resident_id, payload_json, updated_at) VALUES (?, ?, ?)",
                    (default.resident_id, default.model_dump_json(), self.story_now),
                )
            conn.commit()

    def get_overlay(self) -> ResidentOverlayState:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM demo_overlay WHERE resident_id = ?",
                (self._seed["resident"]["resident_id"],),
            ).fetchone()
        if row is None:
            return self.reset_state()
        return ResidentOverlayState.model_validate_json(row["payload_json"])

    def update_overlay(self, patch: dict[str, Any]) -> ResidentOverlayState:
        current = self.get_overlay().model_dump()
        for key, value in patch.items():
            if key == "know_me_card" and isinstance(value, dict):
                merged = dict(current.get("know_me_card", {}))
                merged.update(value)
                current["know_me_card"] = merged
            elif key in current:
                current[key] = value
        updated = ResidentOverlayState.model_validate(current)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO demo_overlay (resident_id, payload_json, updated_at) VALUES (?, ?, ?)",
                (updated.resident_id, updated.model_dump_json(), self.story_now),
            )
            conn.commit()
        return updated

    def get_home_metrics(
        self,
        home_filter: str | None = None,
        overlay: ResidentOverlayState | None = None,
    ) -> list[HomeUnitMetric]:
        active_overlay = overlay or self.get_overlay()
        raw_units = [dict(u) for u in self._seed["home_units"]]
        # Reflect live 51.41 pause count cleanly in LaSalle row
        for unit in raw_units:
            if unit["home_id"] == "lasalle":
                unit["pending_5141_count"] = (
                    0 if active_overlay.carmen_bill_status == "PAUSED_NOTICE_QUEUED" else 1
                )
        metrics = compute_home_metrics(raw_units)
        if home_filter and home_filter.lower() != "all":
            needle = home_filter.lower()
            metrics = [
                m
                for m in metrics
                if needle in m.home_id.lower() or needle in m.home_name.lower()
            ]
        return metrics

    def get_benefit_alert(self, overlay: ResidentOverlayState | None = None) -> dict[str, Any]:
        active_overlay = overlay or self.get_overlay()
        alert = dict(self._seed["benefit_alert"])
        alert["billing_status"] = active_overlay.carmen_bill_status
        alert["spanish_notice_queued"] = active_overlay.spanish_notice_queued
        return alert

    def get_weight_history(self) -> list[dict[str, Any]]:
        now_dt = datetime.fromisoformat(self.story_now)
        return [
            {
                "resident_id": self._seed["resident"]["resident_id"],
                "recorded_at": (now_dt - timedelta(days=int(w["days_ago"]))).isoformat(),
                "date_label": (now_dt - timedelta(days=int(w["days_ago"]))).strftime("%b %d"),
                "weight_lb": float(w["weight_lb"]),
                "recorded_by": w["recorded_by"],
                "reweigh_confirmed": bool(w["reweigh_confirmed"]),
            }
            for w in self._seed["resident"]["weight_history_offsets_days"]
        ]

    def get_resident_seed(self) -> dict[str, Any]:
        return dict(self._seed["resident"])

    def reset_state(self) -> ResidentOverlayState:
        default = _default_overlay(self._seed, self.story_now)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO demo_overlay (resident_id, payload_json, updated_at) VALUES (?, ?, ?)",
                (default.resident_id, default.model_dump_json(), self.story_now),
            )
            conn.commit()
        return default


class FirestoreBigQueryStore(StateStore):
    """LIVE Google Cloud store: BigQuery governed baseline + Firestore real-time overlay."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.story_now = settings.demo_story_now
        self._seed = load_seed_data()
        self._fs_client: Any = None
        self._bq_client: Any = None

    def _fs(self) -> Any:
        if self._fs_client is None:
            from google.cloud import firestore

            self._fs_client = firestore.Client(
                project=self.settings.gcp_project_id,
                database=self.settings.firestore_database,
            )
        return self._fs_client

    def _bq(self) -> Any:
        if self._bq_client is None:
            from google.cloud import bigquery

            self._bq_client = bigquery.Client(
                project=self.settings.gcp_project_id,
                location=self.settings.gcp_region,
            )
        return self._bq_client

    def _doc_ref(self) -> Any:
        return self._fs().collection("demo_state").document("ray_delgado")

    def get_overlay(self) -> ResidentOverlayState:
        snap = self._doc_ref().get()
        if not snap.exists:
            return self.reset_state()
        data = snap.to_dict() or {}
        if not data.get("know_me_card"):
            data["know_me_card"] = dict(self._seed["resident"]["know_me_defaults"])
        data.setdefault("resident_id", self._seed["resident"]["resident_id"])
        data.setdefault("story_now", self.story_now)
        return ResidentOverlayState.model_validate(data)

    def update_overlay(self, patch: dict[str, Any]) -> ResidentOverlayState:
        current = self.get_overlay().model_dump()
        for key, value in patch.items():
            if key == "know_me_card" and isinstance(value, dict):
                merged = dict(current.get("know_me_card", {}))
                merged.update(value)
                current["know_me_card"] = merged
            elif key in current:
                current[key] = value
        updated = ResidentOverlayState.model_validate(current)
        self._doc_ref().set(updated.model_dump())
        return updated

    def get_home_metrics(
        self,
        home_filter: str | None = None,
        overlay: ResidentOverlayState | None = None,
    ) -> list[HomeUnitMetric]:
        active_overlay = overlay or self.get_overlay()
        table = f"`{self.settings.gcp_project_id}.{self.settings.bq_dataset}.v_five_home_executive_summary`"
        sql = f"SELECT * FROM {table} ORDER BY home_id"
        rows = [dict(r.items()) for r in self._bq().query(sql).result()]
        metrics: list[HomeUnitMetric] = []
        for r in rows:
            if r["home_id"] == "lasalle":
                r["pending_5141_count"] = (
                    0 if active_overlay.carmen_bill_status == "PAUSED_NOTICE_QUEUED" else 1
                )
            metrics.append(HomeUnitMetric.model_validate(r))
        if home_filter and home_filter.lower() != "all":
            needle = home_filter.lower()
            metrics = [
                m
                for m in metrics
                if needle in m.home_id.lower() or needle in m.home_name.lower()
            ]
        return metrics

    def get_benefit_alert(self, overlay: ResidentOverlayState | None = None) -> dict[str, Any]:
        active_overlay = overlay or self.get_overlay()
        table = f"`{self.settings.gcp_project_id}.{self.settings.bq_dataset}.veteran_benefit_alerts`"
        rows = [dict(r.items()) for r in self._bq().query(f"SELECT * FROM {table} LIMIT 1").result()]
        alert = rows[0] if rows else dict(self._seed["benefit_alert"])
        if hasattr(alert.get("award_effective_date"), "isoformat"):
            alert["award_effective_date"] = alert["award_effective_date"].isoformat()
        if "monthly_family_charge_usd" in alert:
            alert["monthly_family_charge_usd"] = float(alert["monthly_family_charge_usd"])
        alert["billing_status"] = active_overlay.carmen_bill_status
        alert["spanish_notice_queued"] = active_overlay.spanish_notice_queued
        return alert

    def get_weight_history(self) -> list[dict[str, Any]]:
        from google.cloud import bigquery

        table = f"`{self.settings.gcp_project_id}.{self.settings.bq_dataset}.resident_weight_history`"
        sql = f"""
            SELECT resident_id, recorded_at, weight_lb, recorded_by_role, reweigh_confirmed
            FROM {table}
            WHERE recorded_at BETWEEN TIMESTAMP_SUB(@story_now, INTERVAL 30 DAY) AND @story_now
            ORDER BY recorded_at ASC
        """
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter(
                    "story_now", "TIMESTAMP", datetime.fromisoformat(self.story_now)
                )
            ]
        )
        rows = [dict(r.items()) for r in self._bq().query(sql, job_config=job_config).result()]
        out: list[dict[str, Any]] = []
        for r in rows:
            dt = r["recorded_at"]
            out.append(
                {
                    "resident_id": r["resident_id"],
                    "recorded_at": dt.isoformat(),
                    "date_label": dt.strftime("%b %d"),
                    "weight_lb": float(r["weight_lb"]),
                    "recorded_by": r["recorded_by_role"],
                    "reweigh_confirmed": bool(r["reweigh_confirmed"]),
                }
            )
        return out

    def get_resident_seed(self) -> dict[str, Any]:
        return dict(self._seed["resident"])

    def reset_state(self) -> ResidentOverlayState:
        default = _default_overlay(self._seed, self.story_now)
        self._doc_ref().set(default.model_dump())
        return default


_STORE_CACHE: dict[tuple[str, ...], StateStore] = {}
_STORE_LOCK = threading.Lock()


def clear_state_store_cache() -> None:
    """Clear cached StateStore instances (used in tests or mode switches)."""
    with _STORE_LOCK:
        _STORE_CACHE.clear()


def build_state_store(settings: Settings) -> StateStore:
    """Return a cached explicit LIVE or REPLAY StateStore (never silently falling back)."""
    backend = settings.state_store_backend.lower()
    use_sqlite = backend == "sqlite" or (
        backend == "auto" and settings.demo_mode.upper() == "REPLAY"
    )
    if use_sqlite:
        key = ("sqlite", str(Path(settings.offline_sqlite_path).resolve()), settings.demo_story_now)
    else:
        key = (
            "firestore_bq",
            settings.gcp_project_id,
            settings.gcp_region,
            settings.firestore_database,
            settings.bq_dataset,
            settings.demo_story_now,
        )
    with _STORE_LOCK:
        cached = _STORE_CACHE.get(key)
        if cached is not None:
            return cached
        store: StateStore = (
            SQLiteStateStore(settings.offline_sqlite_path, settings.demo_story_now)
            if use_sqlite
            else FirestoreBigQueryStore(settings)
        )
        _STORE_CACHE[key] = store
        return store
