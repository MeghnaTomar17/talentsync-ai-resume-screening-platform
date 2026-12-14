"""
Centralized FastAPI backend configuration.

Uses Pydantic settings when available and falls back to environment-backed
defaults in local environments that do not yet have pydantic-settings installed.
"""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
except ImportError:  # pragma: no cover - compatibility for current local venv
    import os

    from dotenv import dotenv_values
    from pydantic import BaseModel

    SettingsConfigDict = dict

    class BaseSettings(BaseModel):
        def __init__(self, **values):
            env_values = {
                **dotenv_values(".env"),
                **os.environ,
            }
            field_values = {}
            for field_name in self.model_fields:
                env_name = field_name.upper()
                if env_name in env_values:
                    field_values[field_name] = env_values[env_name]
            field_values.update(values)
            super().__init__(**field_values)


class Settings(BaseSettings):
    app_name: str = "TalentSync API"
    app_description: str = "AI-Powered Resume Screening and Career Intelligence Platform"
    app_version: str = "1.0.0"
    # "development" (default) or "production". Production refuses to start
    # with unsafe settings (see production_problems) and hides the API docs.
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    # Explicit browser origins allowed to call the API with credentials.
    # Never "*" (a wildcard with credentials lets any website use a signed-in session).
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 30.0
    gemini_max_retries: int = 1          # extra attempts for transient provider errors only
    ai_daily_limit_per_user: int = 20    # Coach + Roadmap requests per user per 24 hours
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    faiss_index_dir: str = "faiss_index"
    jobs_dataset_path: str = "datasets/jobs.csv"
    upload_dir: str = "uploads"
    log_dir: str = "logs"
    log_file: str = "talentsync-api.log"
    log_max_bytes: int = 1_048_576
    log_backup_count: int = 5
    default_job_match_count: int = 5

    # Database (PostgreSQL in development and production; SQLite only for tests).
    # Example: postgresql+psycopg://talentsync:CHANGE_ME@localhost:5432/talentsync
    database_url: str = "postgresql+psycopg://talentsync:talentsync@localhost:5432/talentsync"

    # Private resume file storage (never served publicly)
    storage_dir: str = "storage"

    # Sessions (HttpOnly cookie holding a random token; only its hash is stored)
    session_cookie_name: str = "ts_session"
    session_ttl_hours: int = 12
    # Set to true whenever the site is served over HTTPS (always in production)
    session_cookie_secure: bool = False
    password_min_length: int = 10

    # Google OpenID Connect is opt-in. The transient Authlib session cookie is
    # separate from the application login cookie and is used only for state,
    # nonce, and PKCE data during the authorization-code flow.
    google_oauth_enabled: bool = False
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None
    google_frontend_url: str = "http://localhost:5173"
    google_oauth_session_secret: str | None = None

    # Version of the Gemini data-use notice shown in the consent dialog
    # (changing it asks every user to review the notice and agree again)
    consent_policy_version: str = "2026-11-13"

    # Simple per-process rate limits (requests per minute)
    rate_limit_login_per_minute: int = 10
    rate_limit_register_per_minute: int = 5
    rate_limit_upload_per_minute: int = 20
    rate_limit_analysis_per_minute: int = 30
    rate_limit_ai_per_minute: int = 10
    # Sign-in attempts per account (email) in 15 minutes, from any address:
    # slows password guessing against one account spread over many IPs
    rate_limit_login_per_account: int = 20

    # Upload limits (see pdf_parser/pdf_inspector.py)
    max_upload_mb: int = 5
    max_pdf_pages: int = 10
    max_ocr_pages: int = 5
    # Largest JSON request body accepted (bytes); uploads have their own limit
    max_json_body_bytes: int = 1_048_576
    # Longest resume text accepted by the text endpoints (characters)
    max_resume_text_chars: int = 100_000
    # Stop starting new OCR pages after this many seconds for one PDF
    ocr_time_budget_seconds: float = 60.0

    # Retention (backend/maintenance.py purge): ended sessions and audit
    # events older than these are deleted
    session_retention_days: int = 30
    audit_retention_days: int = 365

    # Recruiter screening limits
    max_batch_files: int = 20          # PDFs per upload request
    max_job_candidates: int = 200      # stored candidates per job
    max_compare_candidates: int = 4    # side-by-side comparison

    # Job retrieval: "faiss" (semantic, default) or "tfidf" (keyword fallback).
    # Use "tfidf" on machines where FAISS cannot be loaded.
    retrieval_backend: str = "faiss"
    # Before first use, import FAISS + Sentence Transformers in a child
    # process; if that crashes, use TF-IDF instead of crashing the API.
    faiss_startup_probe: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    def production_problems(self) -> list[str]:
        """Settings that are unsafe in production (empty list = fine)."""
        problems = []
        if not self.session_cookie_secure:
            problems.append("SESSION_COOKIE_SECURE must be true (serve the site over HTTPS)")
        if "*" in self.cors_origins or not self.cors_origins:
            problems.append("CORS_ORIGINS must list the site's own https:// origin(s)")
        for origin in self.cors_origins:
            if not origin.startswith("https://"):
                problems.append(f"CORS origin {origin!r} is not https://")
        lowered = self.database_url.lower()
        if lowered.startswith("sqlite"):
            problems.append("DATABASE_URL must point to PostgreSQL")
        if any(weak in lowered for weak in (":change_me@", ":talentsync@", ":password@", ":postgres@")):
            problems.append("DATABASE_URL uses a placeholder or default password")
        if self.google_oauth_enabled:
            required = {
                "GOOGLE_CLIENT_ID": self.google_client_id,
                "GOOGLE_CLIENT_SECRET": self.google_client_secret,
                "GOOGLE_REDIRECT_URI": self.google_redirect_uri,
                "GOOGLE_OAUTH_SESSION_SECRET": self.google_oauth_session_secret,
            }
            problems.extend(f"{name} is required when GOOGLE_OAUTH_ENABLED=true"
                            for name, value in required.items() if not value)
            if self.google_oauth_session_secret and len(self.google_oauth_session_secret) < 32:
                problems.append("GOOGLE_OAUTH_SESSION_SECRET must contain at least 32 characters")
            if self.google_redirect_uri and not self.google_redirect_uri.startswith("https://"):
                if self.is_production:
                    problems.append("GOOGLE_REDIRECT_URI must use https:// in production")
            if self.google_redirect_uri:
                callback = urlsplit(self.google_redirect_uri)
                if callback.path != "/auth/google/callback" or callback.query or callback.fragment:
                    problems.append("GOOGLE_REDIRECT_URI must be the exact /auth/google/callback URL without query or fragment")
            frontend = urlsplit(self.google_frontend_url)
            if not frontend.scheme or not frontend.netloc or frontend.path not in ("", "/") or frontend.query or frontend.fragment:
                problems.append("GOOGLE_FRONTEND_URL must be an origin URL without a path, query, or fragment")
            if self.is_production and self.google_frontend_url not in self.cors_origins:
                problems.append("GOOGLE_FRONTEND_URL must be listed exactly in CORS_ORIGINS")
            if self.is_production and self.google_frontend_url != "https://talentsync.meghnatomar.live":
                problems.append("GOOGLE_FRONTEND_URL must match the configured TalentSync production frontend")
            if self.is_production and self.google_redirect_uri != "https://api.talentsync.meghnatomar.live/auth/google/callback":
                problems.append("GOOGLE_REDIRECT_URI must match the configured TalentSync production callback")
        return problems

    @property
    def faiss_index_path(self) -> Path:
        return Path(self.faiss_index_dir)

    @property
    def upload_path(self) -> Path:
        return Path(self.upload_dir)

    @property
    def jobs_path(self) -> Path:
        return Path(self.jobs_dataset_path)

    @property
    def storage_path(self) -> Path:
        return Path(self.storage_dir)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def log_path(self) -> Path:
        return Path(self.log_dir) / self.log_file


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
