"""Central configuration and brand constants for LedgerAI backend."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME: str = "LedgerAI"
TAGLINE: str = "Speak. It's recorded."
DEFAULT_LANGUAGE: str = "en"
SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "hi", "ta", "te", "kn", "mr", "bn")
VOICE_LANGUAGES: tuple[str, ...] = (*SUPPORTED_LANGUAGES, "hinglish", "tanglish")

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application settings loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Brand (single source of truth for backend)
    app_name: str = APP_NAME
    tagline: str = TAGLINE

    # Runtime
    app_env: Literal["local", "test", "staging", "prod"] = "local"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Gemini Live & Back-office Models
    gemini_api_key: str = ""
    google_cloud_project: str = ""
    google_cloud_location: str = "asia-south1"
    gemini_live_model: str = "gemini-2.5-flash-native-audio-preview-12-2025"
    gemini_backoffice_model: str = "gemini-2.5-flash"
    gemini_voice_name: str = "Kore"

    # Live VAD & session config
    live_start_of_speech_sensitivity: str = "START_SENSITIVITY_HIGH"
    live_end_of_speech_sensitivity: str = "END_SENSITIVITY_HIGH"
    live_silence_duration_ms: int = 650
    live_prefix_padding_ms: int = 250
    live_enable_session_resumption: bool = True
    live_enable_context_compression: bool = True

    # Guardrails & Secrets
    confirm_token_secret: str = Field(default="dev-confirm-token-secret-change-me")
    approval_signing_secret: str = Field(default="dev-approval-signing-secret-change-me")
    confirm_token_ttl_seconds: int = 60
    approval_ttl_seconds: int = 1800
    duplicate_window_seconds: int = 180
    undo_window_seconds: int = 1800
    sanity_max_qty: float = 10000.0
    sanity_max_amount_paise: int = 50_000_000  # ₹5,00,000

    # Persistence & Queue
    repo_backend: Literal["memory", "sqlite", "firestore"] = "memory"
    sqlite_db_path: str = "./ledgerai_local.db"
    queue_backend: Literal["memory", "pubsub"] = "memory"
    pubsub_approval_topic: str = "ledgerai-approvals"

    # Auth
    auth_mode: Literal["mock", "firebase"] = "mock"
    firebase_project_id: str = ""

    # Messaging / WhatsApp
    messaging_provider: Literal["mock", "whatsapp_cloud"] = "mock"
    whatsapp_api_version: str = "v21.0"
    whatsapp_phone_number_id: str = ""
    whatsapp_access_token: str = ""
    whatsapp_verify_token: str = "ledgerai-verify-token"
    whatsapp_app_secret: str = ""
    whatsapp_invoice_template: str = "ledgerai_gst_invoice"
    whatsapp_approval_template: str = "ledgerai_owner_approval"

    # Model Armor (optional)
    model_armor_enabled: bool = False
    model_armor_template: str = ""

    # Privacy
    store_raw_audio: bool = False
    audio_retention_days: int = 7

    # Prompts path
    prompts_dir: Path = REPO_ROOT / "prompts"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
