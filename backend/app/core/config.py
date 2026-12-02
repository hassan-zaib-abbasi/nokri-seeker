from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

CommaList = Annotated[list[str], NoDecode]


class AppEnv(str, Enum):
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TEST = "test"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str
    APP_ENV: AppEnv
    API_PREFIX: str
    API_HOST: str
    API_PORT: int
    CORS_ORIGINS: CommaList

    LOG_LEVEL: str
    LOG_FORMAT: Literal["json", "console"]
    LOG_REDACT_KEYS: CommaList

    MONGODB_URI: str
    MONGODB_DB_NAME: str
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = Field(gt=0)

    JWT_SECRET_KEY: SecretStr
    JWT_ALGORITHM: str
    JWT_ISSUER: str
    JWT_AUDIENCE: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(gt=0)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(gt=0)
    REFRESH_TOKEN_BYTES: int = Field(ge=32)
    REFRESH_COOKIE_NAME: str
    REFRESH_COOKIE_PATH: str
    REFRESH_COOKIE_SECURE: bool
    REFRESH_COOKIE_SAMESITE: Literal["strict", "lax", "none"]

    PASSWORD_MIN_LENGTH: int = Field(ge=8)
    PASSWORD_REQUIRE_UPPER: bool
    PASSWORD_REQUIRE_LOWER: bool
    PASSWORD_REQUIRE_DIGIT: bool
    PASSWORD_REQUIRE_SYMBOL: bool
    TEMP_PASSWORD_LENGTH: int = Field(ge=12)
    ARGON2_TIME_COST: int = Field(gt=0)
    ARGON2_MEMORY_COST_KIB: int = Field(gt=0)
    ARGON2_PARALLELISM: int = Field(gt=0)

    ENCRYPTION_KEYS: Annotated[list[SecretStr], NoDecode]

    RATE_LIMIT_ENABLED: bool
    RATE_LIMIT_STORAGE_URI: str
    RATE_LIMIT_AUTH_LOGIN: str
    RATE_LIMIT_AUTH_REFRESH: str
    RATE_LIMIT_AUTH_CHANGE_PASSWORD: str

    PAGINATION_DEFAULT_PAGE_SIZE: int = Field(gt=0)
    PAGINATION_MAX_PAGE_SIZE: int = Field(gt=0)

    ROLE_CACHE_TTL_SECONDS: int = Field(ge=0)
    ADMIN_ROLE_KEY: str
    DEFAULT_USER_ROLE_KEY: str
    ALLOW_SELF_REGISTRATION: bool
    ADMIN_ACTIVITY_RECENT_LIMIT: int = Field(gt=0)

    DISABLED_MODULES: CommaList
    SEED_DIR: Path

    STORAGE_BACKEND: str
    STORAGE_LOCAL_ROOT: Path

    UPLOAD_MAX_SIZE_MB: float = Field(gt=0)
    UPLOAD_ALLOWED_EXTENSIONS: CommaList
    UPLOAD_FILENAME_MAX_LENGTH: int = Field(gt=0)
    RATE_LIMIT_UPLOAD: str

    TEMPLATES_DIR: Path
    DOCUMENT_TEXT_MAX_CHARS: int = Field(gt=0)
    CV_SECTION_HEADINGS: CommaList
    PDF_RENDER_ENGINE: str
    LIBREOFFICE_PATH: str
    CONVERSION_TIMEOUT_SECONDS: int = Field(gt=0)
    OCR_ENABLED: bool
    OCR_TESSERACT_CMD: str
    OCR_LANGUAGES: str
    OCR_MIN_TEXT_CHARS_PER_PAGE: int = Field(ge=0)
    OCR_RENDER_DPI: int = Field(gt=0)

    APP_TIMEZONE: str

    AI_DEFAULT_PROVIDER: str
    ANTHROPIC_API_KEY: SecretStr = SecretStr("")
    ANTHROPIC_TIMEOUT_SECONDS: float = Field(gt=0)
    ANTHROPIC_MAX_RETRIES: int = Field(ge=0)
    AI_MODEL_BULK: str
    AI_MODEL_WRITING: str
    AI_DEFAULT_MAX_TOKENS: int = Field(gt=0)
    AI_STRUCTURED_MAX_ATTEMPTS: int = Field(ge=1)
    AI_SCHEMA_MAX_UNION_PARAMS: int = Field(ge=0)
    AI_CACHE_TTL_HOURS: int = Field(ge=0)
    AI_REFUSAL_FALLBACK_BETA: str
    AI_LOG_PAYLOADS: bool
    AI_PAYLOAD_RETENTION_DAYS: int = Field(gt=0)
    AI_USAGE_LOG_RETENTION_DAYS: int = Field(gt=0)
    AI_USAGE_ROLLUP_INTERVAL_MINUTES: int = Field(gt=0)
    AI_USAGE_ROLLUP_LOOKBACK_DAYS: int = Field(ge=0)
    AI_QUOTA_DEFAULT_DAILY_TOKENS: int = Field(ge=0)
    AI_QUOTA_DEFAULT_MONTHLY_TOKENS: int = Field(ge=0)
    AI_QUOTA_DEFAULT_DAILY_COST_USD: float = Field(ge=0)
    AI_QUOTA_DEFAULT_MONTHLY_COST_USD: float = Field(ge=0)
    AI_QUOTA_WARN_RATIO: float = Field(gt=0, le=1)
    AI_TOP_CONSUMERS_LIMIT: int = Field(gt=0)
    RATE_LIMIT_AI: str

    SCHEDULER_ENABLED: bool
    SCHEDULER_LOCK_TTL_SECONDS: int = Field(gt=0)
    JOB_RUNS_RETENTION_DAYS: int = Field(gt=0)

    EMBEDDING_PROVIDER: str
    EMBEDDING_MODEL: str
    EMBEDDING_CACHE_DIR: Path
    EMBEDDING_THREADS: int = Field(gt=0)
    EMBEDDING_BATCH_SIZE: int = Field(gt=0)
    EMBEDDING_MAX_PER_RUN: int = Field(gt=0)
    EMBEDDING_IDLE_UNLOAD_MINUTES: int = Field(gt=0)
    EMBEDDING_SLOW_MS_PER_TEXT: float = Field(gt=0)
    EMBEDDING_QUEUE_INTERVAL_MINUTES: int = Field(gt=0)
    EMBEDDING_TEXT_MAX_CHARS: int = Field(gt=0)

    PROFILE_COMPLETENESS_FILE: str
    PROFILE_TEXT_MAX_CHARS: int = Field(gt=0)
    RATE_LIMIT_AI_EXTRACT: str

    HTTP_USER_AGENT: str
    JOB_SOURCE_TIMEOUT_SECONDS: float = Field(gt=0)
    JOB_SOURCE_CACHE_MINUTES: int = Field(ge=0)
    JOB_SEARCH_MAX_RESULTS_PER_SOURCE: int = Field(gt=0)
    JOB_SEARCH_DEFAULT_DAYS: int = Field(gt=0)
    JOB_SEARCH_MAX_DAYS: int = Field(gt=0)
    JOB_DEDUP_TITLE_THRESHOLD: int = Field(ge=50, le=100)
    JOB_DEDUP_WINDOW_DAYS: int = Field(gt=0)
    JOB_DESCRIPTION_MAX_CHARS: int = Field(gt=0)
    JOB_IMPORT_MAX_ROWS: int = Field(gt=0)
    JOB_SOURCE_HEALTH_INTERVAL_MINUTES: int = Field(gt=0)
    RATE_LIMIT_JOB_SEARCH: str

    SYSTEM_SETTINGS_CACHE_SECONDS: int = Field(ge=0)
    FX_RATE_PROVIDER: str
    FX_API_URL: str
    FX_CACHE_HOURS: int = Field(gt=0)

    DASHBOARD_NEW_MATCHES_DAYS: int = Field(gt=0)
    DASHBOARD_LIST_LIMIT: int = Field(gt=0)

    EMAIL_SENDER: str
    EMAIL_READER: str
    EMAIL_PRESETS_FILE: str
    EMAIL_TIMEOUT_SECONDS: int = Field(gt=0)
    EMAIL_MAX_ATTACHMENTS_MB: int = Field(gt=0)
    EMAIL_REPLY_LOOKBACK_DAYS: int = Field(gt=0)
    EMAIL_REPLY_MAX_MESSAGES: int = Field(gt=0)
    EMAIL_REPLY_BODY_MAX_CHARS: int = Field(gt=0)
    RATE_LIMIT_EMAIL_SEND: str
    RATE_LIMIT_EMAIL_CHECK: str

    BILLING_ENABLED: bool
    BILLING_PLANS_FILE: str
    BILLING_FEATURES_FILE: str
    BILLING_PROOF_MAX_MB: int = Field(gt=0)
    BILLING_PROOF_EXTENSIONS: CommaList
    BILLING_CACHE_SECONDS: int = Field(ge=0)

    NOTIFY_CHANNELS: CommaList
    NOTIFY_RETENTION_DAYS: int = Field(gt=0)
    NOTIFY_REMINDER_INTERVAL_MINUTES: int = Field(gt=0)
    NOTIFY_DIGEST_INTERVAL_MINUTES: int = Field(gt=0)
    NOTIFY_DIGEST_MAX_ITEMS: int = Field(gt=0)

    ALERTS_TICK_MINUTES: int = Field(gt=0)
    ALERTS_MAX_PER_USER: int = Field(gt=0)
    ALERTS_BATCH_SIZE: int = Field(gt=0)
    ALERTS_SEEN_MAX: int = Field(gt=0)

    AUTOMATION_ENABLED: bool
    AUTOMATION_RUN_INLINE: bool
    AUTOMATION_DEFAULT_CDP_URL: str
    AUTOMATION_STEP_TIMEOUT_SECONDS: float = Field(gt=0)
    AUTOMATION_SEARCH_PAGES: int = Field(ge=1, le=10)
    AUTOMATION_MAX_PER_RUN: int = Field(ge=1)
    AUTOMATION_MAX_RUNS_PER_TICK: int = Field(ge=1)
    AUTOMATION_QUEUE_INTERVAL_MINUTES: int = Field(gt=0)
    AUTOMATION_RETENTION_INTERVAL_MINUTES: int = Field(gt=0)
    AUTOMATION_RUN_RETENTION_DAYS: int = Field(gt=0)

    ASSISTANT_MAX_STEPS: int = Field(ge=1, le=50)
    ASSISTANT_TOOL_RESULT_MAX_CHARS: int = Field(ge=1000)
    RATE_LIMIT_ASSISTANT: str
    RATE_LIMIT_MCP: str

    FIRST_ADMIN_EMAIL: str | None = None
    FIRST_ADMIN_PASSWORD: SecretStr | None = None
    FIRST_ADMIN_FULL_NAME: str | None = None

    @field_validator(
        "BILLING_PROOF_EXTENSIONS",
        "NOTIFY_CHANNELS",
        "CORS_ORIGINS",
        "LOG_REDACT_KEYS",
        "DISABLED_MODULES",
        "UPLOAD_ALLOWED_EXTENSIONS",
        "CV_SECTION_HEADINGS",
        mode="before",
    )
    @classmethod
    def _split_comma_list(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("ENCRYPTION_KEYS", mode="before")
    @classmethod
    def _split_keys(cls, value: object) -> object:
        if isinstance(value, str):
            keys = [item.strip() for item in value.split(",") if item.strip()]
            if not keys:
                raise ValueError("at least one encryption key is required")
            return keys
        return value

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def _secret_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters")
        return value

    @property
    def is_production(self) -> bool:
        return self.APP_ENV is AppEnv.PRODUCTION


@lru_cache
def get_settings() -> Settings:
    return Settings()
