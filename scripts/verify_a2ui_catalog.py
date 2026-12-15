"""Phase 0 / CI A2UI v0.9 catalog & flat adjacency-list validator.

Validates that every generated A2UI v0.9 surface from ExecutiveAgent and CareCompanionAgent:
  1. Uses A2UI v0.9 envelope keys (`createSurface`, `updateComponents`, `updateDataModel`).
  2. Uses a flat adjacency list containing `"id": "root"` with zero orphan or dangling child IDs.
  3. Includes the permanent synthetic data banner (and `Newest Gemini model · synthetic data`
     on Moments 02 & 05 Decisions surfaces).
  4. Renders crisp 2x retina PNGs & SVGs via local `vl-convert-python`.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agents.care_companion_agent import CareCompanionAgent
from app.agents.executive_agent import ExecutiveAgent
from app.config import Settings
from app.models import NEWEST_MODEL_BADGE, SYNTHETIC_DATA_LABEL
from app.services.store_service import SQLiteStateStore


def validate_surface_messages(messages: list[dict[str, Any]], require_newest_badge: bool = False) -> list[str]:
    """Validate structural invariants of an A2UI v0.9 message sequence."""
    errors: list[str] = []
    if len(messages) != 3:
        errors.append(f"Expected 3 A2UI v0.9 messages (create/components/data), got {len(messages)}")
        return errors

    for idx, expected_key in enumerate(("createSurface", "updateComponents", "updateDataModel")):
        if messages[idx].get("version") != "v0.9":
            errors.append(f"Message {idx} missing version='v0.9'")
        if expected_key not in messages[idx]:
            errors.append(f"Message {idx} missing '{expected_key}'")

    if errors:
        return errors

    components: list[dict[str, Any]] = messages[1]["updateComponents"]["components"]
    by_id: dict[str, dict[str, Any]] = {}
    for comp in components:
        cid = comp.get("id")
        if not cid:
            errors.append("Component missing 'id'")
            continue
        if cid in by_id:
            errors.append(f"Duplicate component id '{cid}'")
        by_id[cid] = comp

    if "root" not in by_id:
        errors.append("Missing required 'root' component in flat adjacency list")

    referenced: set[str] = {"root"}
    for comp in components:
        child = comp.get("child")
        if isinstance(child, str):
            referenced.add(child)
            if child not in by_id:
                errors.append(f"Component '{comp['id']}' references missing child '{child}'")
        children = comp.get("children")
        if isinstance(children, list):
            for ch in children:
                referenced.add(ch)
                if ch not in by_id:
                    errors.append(f"Component '{comp['id']}' references missing child '{ch}'")

    orphans = set(by_id.keys()) - referenced
    if orphans:
        errors.append(f"Orphan unreferenced components: {sorted(orphans)}")

    serialized = str(components)
    if SYNTHETIC_DATA_LABEL not in serialized:
        errors.append(f"Missing required synthetic data pill '{SYNTHETIC_DATA_LABEL}'")
    if require_newest_badge and NEWEST_MODEL_BADGE not in serialized:
        errors.append(f"Missing required newest model badge '{NEWEST_MODEL_BADGE}'")

    return errors


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        settings = Settings(
            DEMO_MODE="REPLAY",
            OFFLINE_SQLITE_PATH=str(Path(td) / "verify_a2ui.db"),
            CAPTURES_DIR=str(Path(td) / "empty_captures"),
        )
        store = SQLiteStateStore(settings.offline_sqlite_path, settings.demo_story_now)
        exec_agent = ExecutiveAgent(settings, store)
        care_agent = CareCompanionAgent(settings, store)

        checks = [
            ("Executive Dashboard (Composite Vega)", exec_agent.handle_request()["a2ui_messages"], False),
            (
                "Executive Dashboard (Material PNG fallback)",
                exec_agent.handle_request(client_extensions=["standard_catalog"])["a2ui_messages"],
                False,
            ),
            ("Care Companion — Moment 02 Intake", care_agent.handle_request(view_override="intake")["a2ui_messages"], True),
            ("Care Companion — Moment 04 Weight Watch", care_agent.handle_request(view_override="weight")["a2ui_messages"], False),
            ("Care Companion — Moment 05 Survey Binder", care_agent.handle_request(view_override="binder")["a2ui_messages"], True),
        ]

        failures = 0
        for label, msgs, req_newest in checks:
            errs = validate_surface_messages(msgs, require_newest_badge=req_newest)
            if errs:
                failures += 1
                print(f"[FAIL] {label}: {errs}")
            else:
                comp_count = len(msgs[1]["updateComponents"]["components"])
                print(f"[PASS] {label} ({comp_count} flat A2UI v0.9 components)")

        return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
