from functools import lru_cache
from typing import List, Optional, Union
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import json


class Settings(BaseSettings):
    PROJECT_NAME: str = "AICTE Security Deposit & FDR Management Portal Backend"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"

    # PostgreSQL Database settings
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "fdr_admin"
    POSTGRES_PASSWORD: str = "fdr_dev_password_only"
    POSTGRES_DB: str = "fdr_db"
    DATABASE_URL: str | None = None

    # Security & JWT Authentication
    SECRET_KEY: str = "aicte-fdr-portal-super-secret-dev-jwt-key-2026-sih"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Private Document Storage
    STORAGE_DIR: str = "storage"
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB

    # OCR & Document Extraction Pipeline Settings
    OCR_ENABLED: bool = True
    OCR_ENGINE: str = "tesseract"
    OCR_MAX_PAGES: int = 10
    OCR_TESSERACT_CMD: Optional[str] = None

    # Open Policy Agent (OPA) Integration Settings
    OPA_ENABLED: bool = True
    OPA_SERVER_URL: str = "http://opa:8181"
    OPA_TIMEOUT_SECONDS: int = 5
    OPA_FAIL_CLOSED: bool = True

    # Operational & Simulation Settings
    MATURITY_WARNING_DAYS: List[int] = [90, 60, 30, 15, 0]
    MOCK_BANK_MODE: str = "SIMULATED"
    SCHEDULER_ENABLED: bool = True

    # Bank Verification Provider & Integration Gateway Settings
    BANK_PROVIDER_TYPE: str = "SIMULATED"  # "PRISM", "SIMULATED", "SANDBOX", "HTTP_REST", "LIVE"
    BANK_API_BASE_URL: Optional[str] = None
    BANK_API_KEY: Optional[str] = None
    BANK_API_CLIENT_ID: Optional[str] = None
    BANK_API_CLIENT_SECRET: Optional[str] = None
    BANK_API_TIMEOUT_SECONDS: int = 10
    BANK_API_MAX_RETRIES: int = 3

    # Stoplight Prism Mock Server & OpenAPI Specification Settings
    PRISM_MOCK_URL: str = "http://prism:4010"
    OPENAPI_SPEC_PATH: str = "openapi/bank-verification-api.yaml"

    # Email & SMS Notification Provider Settings (Phase 7 & Gmail API)
    EMAIL_PROVIDER_TYPE: str = "MOCK"  # "MOCK", "SMTP", "HTTP_REST", "GMAIL"
    EMAIL_PROVIDER: str = "mock"  # Alias matching user request: "gmail", "smtp", "mock"
    EMAIL_MODE: str = "simulated"  # "real" or "simulated" (simulated ensures zero external internet emails)
    DEMO_MODE: bool = True
    DEMO_EMAIL_ALLOWLIST: List[str] = [
        "accounts@coep.example.edu",
        "principal@coep.example.edu",
        "accounts@vjti.example.edu",
        "principal@vjti.example.edu",
        "registrar@dtu.example.edu",
        "demo-notifications@fdrpravah.example.edu",
    ]
    GMAIL_CLIENT_ID: Optional[str] = None
    GMAIL_CLIENT_SECRET: Optional[str] = None
    GMAIL_REDIRECT_URI: str = "http://localhost:8000/api/v1/notifications/gmail/oauth2callback"
    GMAIL_SENDER_EMAIL: Optional[str] = "admin.aicte@gmail.com"
    GMAIL_TOKEN_PATH: str = "credentials/gmail_token.json"
    GMAIL_CREDENTIALS_PATH: Optional[str] = "credentials/gmail_credentials.json"

    EMAIL_SMTP_HOST: Optional[str] = "smtp.gmail.com"
    EMAIL_SMTP_PORT: int = 587
    EMAIL_SMTP_USER: Optional[str] = "admin.aicte@gmail.com"
    EMAIL_SMTP_PASSWORD: Optional[str] = None
    EMAIL_FROM_ADDRESS: str = "admin.aicte@gmail.com"

    SMS_PROVIDER_TYPE: str = "MOCK"  # "MOCK", "CDAC_GOV", "HTTP_REST"
    SMS_API_BASE_URL: Optional[str] = None
    SMS_API_KEY: Optional[str] = None
    SMS_SENDER_ID: str = "AICTEF"

    NOTIFICATION_MAX_RETRIES: int = 3
    NOTIFICATION_RETRY_BACKOFF_SECONDS: int = 300  # Base exponential backoff in seconds

    # CORS Configuration
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:4321",
        "http://localhost:5000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:4321",
        "http://127.0.0.1:5000",
    ]

    @field_validator("DEMO_EMAIL_ALLOWLIST", mode="before")
    @classmethod
    def assemble_demo_allowlist(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    return [item.strip().lower() for item in json.loads(v) if item.strip()]
                except Exception:
                    pass
            return [i.strip().lower() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return [str(i).strip().lower() for i in v if str(i).strip()]
        return []

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        return []

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            if self.SECRET_KEY == "aicte-fdr-portal-super-secret-dev-jwt-key-2026-sih":
                raise ValueError("Production environment cannot use default development SECRET_KEY.")
            if len(self.SECRET_KEY) < 32:
                raise ValueError("Production SECRET_KEY must be at least 32 characters long.")
            if self.POSTGRES_PASSWORD == "fdr_dev_password_only":
                raise ValueError("Production environment cannot use default development POSTGRES_PASSWORD.")
        return self

    @property
    def sync_database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()


settings = get_settings()
