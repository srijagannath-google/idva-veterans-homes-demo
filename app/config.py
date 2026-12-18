"""Application configuration loaded from environment variables / .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEMO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed runtime settings for both idva-a2a and idva-studio services."""

    model_config = SettingsConfigDict(
        env_file=str(DEMO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    demo_mode: Literal["LIVE", "REPLAY"] = Field(default="LIVE", alias="DEMO_MODE")
    state_store_backend: Literal["auto", "sqlite", "gcp"] = Field(
        default="auto", alias="STATE_STORE_BACKEND"
    )
    demo_story_now: str = Field(
        default="2027-01-13T20:30:00-06:00", alias="DEMO_STORY_NOW"
    )

    # Isolated GCP Sandbox
    gcp_project_id: str = Field(
        default="idva-veterans-homes-demo", alias="GCP_PROJECT_ID"
    )
    gcp_region: str = Field(default="us-central1", alias="GCP_REGION")
    gcp_agent_platform_location: str = Field(
        default="us", alias="GCP_AGENT_PLATFORM_LOCATION"
    )
    gcs_fixtures_bucket: str = Field(
        default="idva-veterans-homes-demo-fixtures", alias="GCS_FIXTURES_BUCKET"
    )
    bq_dataset: str = Field(default="idva_demo", alias="BQ_DATASET")
    firestore_database: str = Field(default="(default)", alias="FIRESTORE_DATABASE")
    runtime_service_account: str = Field(
        default="idva-demo-runtime@idva-veterans-homes-demo.iam.gserviceaccount.com",
        alias="RUNTIME_SERVICE_ACCOUNT",
    )

    # Document AI (Pages 1-2 OCR only; Page 3 POLST is strictly scan-only)
    docai_location: str = Field(default="us", alias="DOCAI_LOCATION")
    docai_processor_id: str = Field(default="", alias="DOCAI_PROCESSOR_ID")

    # Cloud Speech-to-Text V2 (Dedicated clinical dictation model, en-US)
    stt_location: str = Field(default="us", alias="STT_LOCATION")
    stt_medical_model: str = Field(
        default="medical_dictation", alias="STT_MEDICAL_MODEL"
    )

    # Model Armor & Cloud DLP
    model_armor_location: str = Field(default="us-central1", alias="MODEL_ARMOR_LOCATION")
    model_armor_template_id: str = Field(
        default="idva-demo-guardrails", alias="MODEL_ARMOR_TEMPLATE_ID"
    )

    # Smaller / general tasks model (Gemini 3.8 Flash on Gemini Enterprise Agent Platform)
    enterprise_gemini_model: str = Field(
        default="gemini-3.8-flash", alias="ENTERPRISE_GEMINI_MODEL"
    )

    # Dedicated clinical & medical AI model (MedGemma 2: medical docs, nurse dictation, SBAR, rounding)
    medgemma_model: str = Field(
        default="medgemma-2", alias="MEDGEMMA_MODEL"
    )
    medgemma_location: str = Field(
        default="us-central1", alias="MEDGEMMA_LOCATION"
    )

    # Live voice & translation models
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    decisions_model: str = Field(default="gemini-decision-1", alias="DECISIONS_MODEL")
    live_model: str = Field(default="gemini-4-live", alias="LIVE_MODEL")
    live_translate_model: str = Field(
        default="gemini-4-live-translate", alias="LIVE_TRANSLATE_MODEL"
    )
    live_translate_alt_model: str = Field(
        default="gemini-4-live-translate", alias="LIVE_TRANSLATE_ALT_MODEL"
    )

    # Pinned preset library voices (Illinois BIPA / zero voiceprints pledge)
    live_translate_voice_es: str = Field(
        default="Aoede", alias="LIVE_TRANSLATE_VOICE_ES"
    )
    live_translate_voice_en: str = Field(
        default="Kore", alias="LIVE_TRANSLATE_VOICE_EN"
    )

    # A2UI Catalog & GCS Signed URL config
    a2ui_chart_mode: Literal["auto", "composite_vega", "material_png"] = Field(
        default="auto", alias="A2UI_CHART_MODE"
    )
    signed_url_ttl_seconds: int = Field(default=7200, alias="SIGNED_URL_TTL_SECONDS")

    # Public URLs
    a2a_base_url: str = Field(default="http://localhost:8081", alias="A2A_BASE_URL")
    studio_base_url: str = Field(default="http://localhost:8080", alias="STUDIO_BASE_URL")

    # Local Offline Replay (zero local Docker required)
    offline_sqlite_path: str = Field(
        default=str(DEMO_ROOT / "captures" / "demo_replay_state.db"),
        alias="OFFLINE_SQLITE_PATH",
    )
    captures_dir: str = Field(
        default=str(DEMO_ROOT / "captures" / "latest"), alias="CAPTURES_DIR"
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings()


def reset_settings_cache() -> None:
    """Clear settings cache (used in tests and explicit mode switches)."""
    get_settings.cache_clear()
