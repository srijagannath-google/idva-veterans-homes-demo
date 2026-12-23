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

    # Federal VA Lighthouse Sandbox API (Synthetic Test Data Only — https://sandbox-api.va.gov)
    va_sandbox_base_url: str = Field(
        default="https://sandbox-api.va.gov", alias="VA_SANDBOX_BASE_URL"
    )
    va_confirmation_api_key: str = Field(default="", alias="VA_CONFIRMATION_API_KEY")
    va_reference_data_api_key: str = Field(default="", alias="VA_REFERENCE_DATA_API_KEY")
    va_benefits_intake_api_key: str = Field(default="", alias="VA_BENEFITS_INTAKE_API_KEY")

    va_verification_client_id: str = Field(default="", alias="VA_VERIFICATION_CLIENT_ID")
    va_verification_client_secret: str = Field(default="", alias="VA_VERIFICATION_CLIENT_SECRET")
    va_verification_auth_url: str = Field(
        default="https://sandbox-api.va.gov/oauth2/veteran-verification/v1/authorization",
        alias="VA_VERIFICATION_AUTH_URL",
    )
    va_verification_token_url: str = Field(
        default="https://sandbox-api.va.gov/oauth2/veteran-verification/v1/token",
        alias="VA_VERIFICATION_TOKEN_URL",
    )

    va_claims_client_id: str = Field(default="", alias="VA_CLAIMS_CLIENT_ID")
    va_claims_client_secret: str = Field(default="", alias="VA_CLAIMS_CLIENT_SECRET")
    va_claims_auth_url: str = Field(
        default="https://sandbox-api.va.gov/oauth2/claims/v1/authorization",
        alias="VA_CLAIMS_AUTH_URL",
    )
    va_claims_token_url: str = Field(
        default="https://sandbox-api.va.gov/oauth2/claims/v1/token",
        alias="VA_CLAIMS_TOKEN_URL",
    )

    # Server-to-Server OAuth 2.0 Client Credentials Grant (CCG — RS256 JWT, zero callback URL)
    va_ccg_client_id: str = Field(default="", alias="VA_CCG_CLIENT_ID")
    va_ccg_private_key_pem: str = Field(default="", alias="VA_CCG_PRIVATE_KEY_PEM")
    va_ccg_private_key_path: str = Field(default="", alias="VA_CCG_PRIVATE_KEY_PATH")
    va_ccg_key_id: str = Field(default="", alias="VA_CCG_KEY_ID")
    va_ccg_token_url: str = Field(
        default="https://sandbox-api.va.gov/oauth2/veteran-verification/system/v1/token",
        alias="VA_CCG_TOKEN_URL",
    )
    va_ccg_audience: str = Field(
        default="https://deptva-eval.okta.com/oauth2/ausi3u00gw66b9Ojk2p7/v1/token",
        alias="VA_CCG_AUDIENCE",
    )
    va_ccg_scopes: str = Field(
        default=(
            "veteran_status.read service_history.read disability_rating.read "
            "disability_rating_summary.read enrolled_benefits.read flashes.read "
            "permanent_and_total_disability.read"
        ),
        alias="VA_CCG_SCOPES",
    )

    # Server-to-Server VA FHIR R4 CCG (Patient Health & Clinical Data — zero ID.me)
    va_fhir_patient_health_client_id: str = Field(
        default="", alias="VA_FHIR_PATIENT_HEALTH_CLIENT_ID"
    )
    va_fhir_patient_health_token_url: str = Field(
        default="https://sandbox-api.va.gov/oauth2/health/system/v1/token",
        alias="VA_FHIR_PATIENT_HEALTH_TOKEN_URL",
    )
    va_fhir_patient_health_audience: str = Field(
        default="https://deptva-eval.okta.com/oauth2/aus8nm1q0f7VQ0a482p7/v1/token",
        alias="VA_FHIR_PATIENT_HEALTH_AUDIENCE",
    )
    va_fhir_clinical_data_client_id: str = Field(
        default="", alias="VA_FHIR_CLINICAL_DATA_CLIENT_ID"
    )
    va_fhir_clinical_data_token_url: str = Field(
        default="https://sandbox-api.va.gov/oauth2/clinical-health/system/v1/token",
        alias="VA_FHIR_CLINICAL_DATA_TOKEN_URL",
    )
    va_fhir_clinical_data_audience: str = Field(
        default="https://deptva-eval.okta.com/oauth2/auscrw87nwZg3TXGU2p7/v1/token",
        alias="VA_FHIR_CLINICAL_DATA_AUDIENCE",
    )

    oauth_redirect_base_url: str = Field(default="", alias="OAUTH_REDIRECT_BASE_URL")
    va_max_requests_per_minute: int = Field(default=50, alias="VA_MAX_REQUESTS_PER_MINUTE")
    va_reference_cache_ttl_seconds: int = Field(
        default=900, alias="VA_REFERENCE_CACHE_TTL_SECONDS"
    )

    # Local Offline Replay (zero local Docker required)
    offline_sqlite_path: str = Field(
        default=str(DEMO_ROOT / "captures" / "demo_replay_state.db"),
        alias="OFFLINE_SQLITE_PATH",
    )
    captures_dir: str = Field(
        default=str(DEMO_ROOT / "captures" / "latest"), alias="CAPTURES_DIR"
    )

    def effective_oauth_redirect_base_url(self) -> str:
        """Return exact base URL (no trailing slash) for VA OAuth callback registration."""
        base = (self.oauth_redirect_base_url or self.studio_base_url or "http://localhost:8080").strip()
        return base.rstrip("/")

    def va_credentials_readiness(self) -> dict[str, bool]:
        """Return non-secret boolean readiness flags for VA Lighthouse Sandbox slots."""
        has_ccg_key = bool(self.va_ccg_private_key_pem.strip()) or (
            bool(self.va_ccg_private_key_path.strip())
            and Path(self.va_ccg_private_key_path.strip()).expanduser().is_file()
        )
        return {
            "tier1_confirmation": bool(self.va_confirmation_api_key.strip()),
            "tier1_reference_data": bool(self.va_reference_data_api_key.strip()),
            "tier1_benefits_intake": bool(self.va_benefits_intake_api_key.strip()),
            "tier2_verification_ccg": bool(self.va_ccg_client_id.strip() and has_ccg_key),
            "tier2_fhir_patient_health_ccg": bool(
                self.va_fhir_patient_health_client_id.strip() and has_ccg_key
            ),
            "tier2_fhir_clinical_data_ccg": bool(
                self.va_fhir_clinical_data_client_id.strip() and has_ccg_key
            ),
            "tier2_verification_oauth": bool(
                self.va_verification_client_id.strip()
                and self.va_verification_client_secret.strip()
            ),
            "tier2_claims_oauth": bool(
                self.va_claims_client_id.strip() and self.va_claims_client_secret.strip()
            ),
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings()


def reset_settings_cache() -> None:
    """Clear settings cache (used in tests and explicit mode switches)."""
    get_settings.cache_clear()
