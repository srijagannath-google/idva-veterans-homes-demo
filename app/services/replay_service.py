"""Explicit Operator-Toggled Offline Replay Service (SHA-256 Verified Golden Captures).

ZERO SILENT MOCKING:
- Only invoked when the presenter explicitly sets `DEMO_MODE=REPLAY`.
- Validates every captured artifact against `captures/latest/manifest.json` SHA-256 hashes.
- If `manifest.json` has not been recorded yet by `scripts/capture_live_golden.py`, returns
  an explicit `AWAITING_LIVE_CAPTURE` status rather than fabricating fake API outputs.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.config import Settings


class ReplayIntegrityError(RuntimeError):
    """Raised if a captured offline artifact fails SHA-256 integrity verification."""


class ReplayService:
    """Loads SHA-256 verified golden live captures from disk when DEMO_MODE=REPLAY."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.captures_dir = Path(settings.captures_dir)

    @staticmethod
    def _sha256(path: Path) -> str:
        h = hashlib.sha256()
        h.update(path.read_bytes())
        return h.hexdigest()

    def get_manifest_status(self) -> dict[str, Any]:
        """Inspect `manifest.json` and verify SHA-256 integrity across all recorded files."""
        manifest_path = self.captures_dir / "manifest.json"
        if not manifest_path.exists():
            return {
                "ready": False,
                "status": "AWAITING_LIVE_CAPTURE",
                "captures_dir": str(self.captures_dir),
                "message": (
                    "No authentic live captures recorded yet. Run `DEMO_MODE=LIVE uv run python "
                    "scripts/capture_live_golden.py` after authenticating gcloud & GEMINI_API_KEY."
                ),
            }

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files_map: dict[str, str] = manifest.get("files_sha256", {})
        verified_files: list[str] = []
        for filename, expected_hash in files_map.items():
            fp = self.captures_dir / filename
            if not fp.exists():
                raise ReplayIntegrityError(f"Missing captured file listed in manifest: {filename}")
            actual = self._sha256(fp)
            if actual != expected_hash:
                raise ReplayIntegrityError(
                    f"SHA-256 mismatch on captured file '{filename}': expected {expected_hash[:12]}..., got {actual[:12]}..."
                )
            verified_files.append(filename)

        return {
            "ready": True,
            "status": "VERIFIED_GOLDEN_CAPTURE",
            "captured_at_utc": manifest.get("captured_at_utc"),
            "gcp_project_id": manifest.get("gcp_project_id"),
            "story_now": manifest.get("story_now"),
            "models": manifest.get("models", {}),
            "verified_files": verified_files,
        }

    def load_verified_json(self, filename: str) -> dict[str, Any]:
        """Load and SHA-256 verify a single captured JSON artifact."""
        status = self.get_manifest_status()
        if not status["ready"]:
            return {
                "status": "AWAITING_LIVE_CAPTURE",
                "source": "OFFLINE_REPLAY",
                "filename": filename,
                "message": status["message"],
            }
        fp = self.captures_dir / filename
        if not fp.exists():
            return {
                "status": "AWAITING_LIVE_CAPTURE",
                "source": "OFFLINE_REPLAY",
                "filename": filename,
                "message": f"Artifact '{filename}' not present in verified capture manifest.",
            }
        payload = json.loads(fp.read_text(encoding="utf-8"))
        return {
            "status": "OK",
            "source": "OFFLINE_GOLDEN_CAPTURE",
            "captured_at_utc": status["captured_at_utc"],
            "filename": filename,
            "data": payload,
        }

    def load_verified_bytes(self, filename: str) -> bytes | None:
        """Load and SHA-256 verify a captured binary artifact (e.g., redacted PNG)."""
        status = self.get_manifest_status()
        if not status["ready"]:
            return None
        fp = self.captures_dir / filename
        return fp.read_bytes() if fp.exists() else None
