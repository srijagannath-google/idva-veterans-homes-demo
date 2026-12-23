"""Static AST & policy audit enforcing Universal Empirical Integrity (Zero Mocking) and IP hygiene."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from app.config import DEMO_ROOT, Settings
from app.services.decisions_service import DecisionsService
from app.services.docai_service import DocAIService
from app.services.enterprise_gemini_service import EnterpriseGeminiService
from app.services.guardrail_service import GuardrailService
from app.services.medgemma_service import MedGemmaService
from app.services.stt_service import STTService
from app.services.va_sandbox.client import VASandboxClient

FORBIDDEN_MOCK_TOKENS = (
    "mock_success",
    "fake_response",
    "dummy_result",
    "simulate_live",
    "fallback_mock",
    "MagicMock",
    "unittest.mock",
)

FORBIDDEN_INTERNAL_REGEX = re.compile(r"\bgo/[a-z0-9_-]+\b|corp\.google\.com|googleplex\.com", re.IGNORECASE)


def _iter_source_files() -> list[Path]:
    targets: list[Path] = []
    for folder in ("app", "fixtures", "infra", "scripts"):
        base = DEMO_ROOT / folder
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.is_file() and p.suffix in (".py", ".js", ".html", ".css", ".sql", ".sh", ".json"):
                if "generated" in p.parts:
                    continue
                targets.append(p)
    readme = DEMO_ROOT / "README.md"
    if readme.exists():
        targets.append(readme)
    return targets


def test_zero_mock_tokens_and_zero_internal_google_urls_in_demo_codebase() -> None:
    violations: list[str] = []
    for path in _iter_source_files():
        text = path.read_text(encoding="utf-8")
        for token in FORBIDDEN_MOCK_TOKENS:
            if token in text:
                violations.append(f"Forbidden mock token '{token}' in {path.relative_to(DEMO_ROOT)}")
        if FORBIDDEN_INTERNAL_REGEX.search(text):
            violations.append(f"Internal Google link/domain detected in {path.relative_to(DEMO_ROOT)}")
        if path.suffix == ".js" and ".innerHTML" in text:
            violations.append(f"Unsafe .innerHTML usage detected in {path.relative_to(DEMO_ROOT)}")

        if path.suffix == ".py":
            tree = ast.parse(text, filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    mod = getattr(node, "module", "") or ""
                    names = [a.name for a in node.names]
                    if "mock" in mod.lower() or any("mock" in n.lower() for n in names):
                        violations.append(f"Mock import in production Python file {path.relative_to(DEMO_ROOT)}")

    assert violations == [], "Policy violations found:\n" + "\n".join(violations)


def test_live_services_never_silently_mock_when_called_in_replay_mode() -> None:
    replay_settings = Settings(DEMO_MODE="REPLAY")
    with pytest.raises(RuntimeError):
        DocAIService(replay_settings).process_pages_1_and_2(DEMO_ROOT / "fixtures/generated/hines_discharge_fax.pdf")
    with pytest.raises(RuntimeError):
        GuardrailService(replay_settings).deidentify_text("SSN 900-00-1234")
    with pytest.raises(RuntimeError):
        GuardrailService(replay_settings).sanitize_prompt("hello")
    with pytest.raises(RuntimeError):
        DecisionsService(replay_settings).score_intake("redacted text")
    with pytest.raises(RuntimeError):
        STTService(replay_settings).transcribe_medical_dictation(b"\x00\x00")
    with pytest.raises(RuntimeError):
        EnterpriseGeminiService(replay_settings).draft_sbar("txt", [], [])
    with pytest.raises(RuntimeError):
        MedGemmaService(replay_settings).draft_clinical_sbar("txt", [], [])
    with pytest.raises(RuntimeError):
        MedGemmaService(replay_settings).transcribe_medical_document(b"%PDF", "application/pdf")
    with pytest.raises(RuntimeError):
        MedGemmaService(replay_settings).transcribe_nurse_dictation(b"\x00\x00")
    with pytest.raises(RuntimeError):
        MedGemmaService(replay_settings).extract_bedside_rounding("BP 120/72")
    with pytest.raises(RuntimeError):
        VASandboxClient(replay_settings).assert_live_mode()


def test_configured_default_models_match_latest_generation() -> None:
    defaults = Settings()
    assert defaults.live_model == "gemini-4-live"
    assert defaults.live_translate_model == "gemini-4-live-translate"
    assert defaults.enterprise_gemini_model == "gemini-3.8-flash"
    assert defaults.medgemma_model == "medgemma-2"


def test_decisions_service_blocks_unredacted_ssn_before_api_call() -> None:
    live_settings = Settings(DEMO_MODE="LIVE", GEMINI_API_KEY="placeholder-not-sent")
    svc = DecisionsService(live_settings)
    with pytest.raises(ValueError, match="raw SSN"):
        svc.score_intake("Patient SSN: 900-00-1234 Carvedilol 125 mg")


def test_stt_service_rejects_non_medical_dictation_model() -> None:
    bad_settings = Settings(DEMO_MODE="LIVE", STT_MEDICAL_MODEL="long")
    with pytest.raises(ValueError, match="medical_dictation"):
        STTService(bad_settings).transcribe_medical_dictation(b"\x00\x00")
