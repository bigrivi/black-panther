import configparser
import os
import tempfile
from datetime import timedelta
from typing import Literal

from dotenv import load_dotenv
from loguru import logger
from pydantic import model_validator
from pydantic_settings import BaseSettings

load_dotenv()
config_parser = configparser.ConfigParser()

# Supported units for LOGIN_LOCK_TIME_UNIT (see Settings.LOGIN_LOCK_TIME_VALUE)
LOGIN_LOCK_UNITS = {"min": 60, "hour": 3600}
LOCK_UNIT_LABELS = {"min": "minutes", "hour": "hours"}


class Settings(BaseSettings):
    ENVIRONMENT: Literal["dev", "test", "prod"]
    DEBUG: bool = False
    ENABLE_CORS: bool = True
    DATABASE_URL: str = os.getenv("DATABASE_URL")
    # session
    CSRF_ENABLED: bool = True
    TOKEN_SECRET_KEY: str
    TRACE_ID_REQUEST_HEADER_KEY: str = "X-Request-ID"
    SYNC_LOG_TO_DB: bool = False
    # Token
    TOKEN_ALGORITHM: str = "HS256"
    TOKEN_EXPIRE_SECONDS: int = 1800
    TOKEN_REFRESH_EXPIRE_SECONDS: int = 60 * 60 * 24 * 7
    TOKEN_REDIS_PREFIX: str = "black_panther_token"
    TOKEN_REFRESH_REDIS_PREFIX: str = "black_panther_refresh_token"
    # Login sessions (P4-3). All three keys share the "session" prefix.
    SESSION_REDIS_PREFIX: str = "session"
    SESSION_OWNER_REDIS_PREFIX: str = "session_owner"
    SESSION_INDEX_REDIS_PREFIX: str = "session_index"
    # A session's last_seen is written at most once per this many seconds.
    SESSION_TOUCH_SECONDS: int = 60
    # Personal access tokens (P4-12). The prefix lets the middleware route a
    # Bearer value without a database lookup; last_used_at is throttled.
    PAT_TOKEN_PREFIX: str = "bp_pat_"
    PAT_TOUCH_SECONDS: int = 60

    # Outgoing webhooks (P4-12): bounded retries, timeouts and response size.
    WEBHOOK_MAX_ATTEMPTS: int = 3
    WEBHOOK_TIMEOUT_SECONDS: float = 5.0
    WEBHOOK_MAX_RESPONSE_BYTES: int = 65536
    WEBHOOK_RETRY_BASE_SECONDS: float = 1.0

    # Domain event outbox (P5-1).
    EVENT_DISPATCHER_ENABLED: bool = True
    EVENT_MAX_ATTEMPTS: int = 8
    EVENT_BATCH_SIZE: int = 50
    EVENT_POLL_SECONDS: float = 2.0
    EVENT_LOCK_SECONDS: int = 60
    EVENT_RETRY_BASE_SECONDS: float = 2.0
    EVENT_RETENTION_DAYS: int = 7

    # Background task queue (P5-2).
    TASK_WORKER_EMBEDDED: bool = True
    TASK_CONCURRENCY: int = 2
    TASK_PER_USER_LIMIT: int = 3
    TASK_POLL_SECONDS: float = 2.0
    TASK_LOCK_SECONDS: int = 60
    TASK_RESULT_RETENTION_HOURS: int = 24

    # Dashboard widgets (P5-8).
    DASHBOARD_CACHE_TTL_SECONDS: int = 60
    DASHBOARD_QUERY_TIMEOUT_SECONDS: float = 5.0

    # Global search (P5-9).
    SEARCH_MAX_MODULES: int = 8

    # Notification channels and SSE (P5-6).
    SECRETS_ENCRYPTION_KEY: str = ""
    NOTIFY_EMAIL_RATE_PER_HOUR: int = 20
    NOTIFY_MAX_STREAMS_PER_USER: int = 5
    NOTIFICATION_RETENTION_DAYS: int = 90

    # Record activity (P5-7).
    COMMENT_RATE_PER_MINUTE: int = 30
    COMMENT_EDIT_WINDOW_MINUTES: int = 30
    ACTIVITY_EXCLUDE: list[str] = [
        "audit_log",
        "event",
        "job",
        "job_log",
        "login_log",
        "operation_log",
        "online_user",
        "task",
    ]

    # Import/export centre (P5-5).
    EXPORT_MAX_ROWS: int = 100000
    IMPORT_MAX_ROWS: int = 10000
    IMPORT_MAX_FILE_MB: int = 10
    EXPORT_FILE_RETENTION_HOURS: int = 24

    # Recycle bin (P5-4).
    RECYCLE_BIN_MAX_BATCH: int = 200
    #: 0 keeps recycled rows forever.
    RECYCLE_BIN_RETENTION_DAYS: int = 30
    RECYCLE_BIN_EXCLUDE: list[str] = [
        "resource",
        "action",
        "audit_log",
        "event",
        "job",
        "job_log",
        "login_log",
        "operation_log",
        "online_user",
        "task",
    ]
    # Paths that skip JWT authentication entirely (exact match, incl. /api prefix)
    AUTH_PUBLIC_PATHS: list[str] = [
        "/api/auth/login",
        "/api/auth/captcha",
        "/api/auth/token/new",
    ]

    # FastAPI
    FASTAPI_API_PATH: str = "/api"
    FASTAPI_TITLE: str = "BlackPanther backend api"
    FASTAPI_VERSION: str = "0.0.1"
    FASTAPI_DESCRIPTION: str = "Web API for BlackPanther"
    FASTAPI_DOCS_URL: str | None = "/docs"
    FASTAPI_REDOCS_URL: str | None = "/redocs"
    FASTAPI_OPENAPI_URL: str | None = "/openapi"

    @model_validator(mode="before")
    @classmethod
    def validate_openapi_url(cls, values):
        if values["ENVIRONMENT"] == "prod":
            values["FASTAPI_OPENAPI_URL"] = None
        return values

    @model_validator(mode="after")
    def validate_secret_key(self):
        if self.ENVIRONMENT == "prod" and len(self.TOKEN_SECRET_KEY) < 32:
            raise ValueError(
                "TOKEN_SECRET_KEY must be at least 32 characters in prod; "
                'generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        return self

    JWT_USER_REDIS_PREFIX: str = "app:user"
    # Short TTL: every permission change also invalidates the key explicitly,
    # this is only the upper bound for a missed invalidation.
    JWT_USER_REDIS_EXPIRE_SECONDS: int = 60

    MAX_ERROR_LOGIN_NUM: int = 5
    LOGIN_LOCK_TIME_UNIT: str = "min"
    LOGIN_LOCK_TIME_VALUE: int = 30

    @model_validator(mode="after")
    def validate_login_lock_unit(self):
        if self.LOGIN_LOCK_TIME_UNIT not in LOGIN_LOCK_UNITS:
            raise ValueError(
                f"LOGIN_LOCK_TIME_UNIT must be one of {sorted(LOGIN_LOCK_UNITS)}, "
                f"got {self.LOGIN_LOCK_TIME_UNIT!r}"
            )
        return self

    def get_lock_duration(self) -> timedelta:
        """Return the account lock duration derived from settings.

        Returns:
            The lock duration as a ``timedelta``.

        Raises:
            ValueError: When ``LOGIN_LOCK_TIME_UNIT`` is not supported. This is
                also enforced at startup by ``validate_login_lock_unit``.
        """
        unit_seconds = LOGIN_LOCK_UNITS.get(self.LOGIN_LOCK_TIME_UNIT)
        if unit_seconds is None:
            raise ValueError(
                f"Unsupported LOGIN_LOCK_TIME_UNIT {self.LOGIN_LOCK_TIME_UNIT!r}"
            )
        return timedelta(seconds=self.LOGIN_LOCK_TIME_VALUE * unit_seconds)

    def get_lock_duration_text(self) -> str:
        """Human readable lock duration, e.g. ``30 minutes`` / ``2 hours``."""
        return f"{self.LOGIN_LOCK_TIME_VALUE} {LOCK_UNIT_LABELS[self.LOGIN_LOCK_TIME_UNIT]}"

    # DateTime
    DATETIME_TIMEZONE: str = "Asia/Shanghai"
    DATETIME_FORMAT: str = "%Y-%m-%d %H:%M:%S"

    # Middleware
    MIDDLEWARE_CORS: bool = True
    MIDDLEWARE_ACCESS: bool = True

    CORS_ALLOWED_ORIGINS: list[str] = ["http://127.0.0.1:8000", "http://localhost:5173"]
    CORS_EXPOSE_HEADERS: list[str] = [TRACE_ID_REQUEST_HEADER_KEY]
    CORS_ALLOW_HEADERS: list[str] = ["authorization"]

    TMP_FOLDER: str = os.getenv("TMP_FOLDER", os.path.join(tempfile.gettempdir(), "pm"))
    PREVIEW_FOLDER: str = os.getenv(
        "PREVIEW_FOLDER", os.path.join(os.getcwd(), "previews")
    )
    ATTACHMENT_FILE_FOLDER: str = os.getenv(
        "ATTACHMENT_FILE_FOLDER", os.path.join(os.getcwd(), "attachment_files")
    )
    ATTACHMENT_UPLOAD_FILE_SIZE_LIMIT: int = os.getenv(
        "ATTACHMENT_UPLOAD_FILE_SIZE_LIMIT", 2 * 1024 * 1024
    )  # 2M
    ATTACHMENT_UPLOAD_FILE_EXPIRED_DAYS: int = os.getenv(
        "ATTACHMENT_UPLOAD_FILE_EXPIRED_DAYS", 30
    )

    # Storage backend for attachments: "local" (ATTACHMENT_FILE_FOLDER) or
    # "s3" (needs requirements-s3.txt plus the S3_* settings below).
    STORAGE_BACKEND: Literal["local", "s3"] = "local"
    S3_ENDPOINT_URL: str = ""
    S3_REGION: str = ""
    S3_BUCKET: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""

    # Upload whitelist. An upload must match both lists: the extension it
    # declares and the content type it sends.
    ATTACHMENT_ALLOWED_EXTENSIONS: list[str] = [
        "bmp",
        "csv",
        "doc",
        "docx",
        "gif",
        "jpeg",
        "jpg",
        "json",
        "md",
        "pdf",
        "png",
        "ppt",
        "pptx",
        "txt",
        "webp",
        "xls",
        "xlsx",
        "zip",
    ]
    ATTACHMENT_ALLOWED_MIME_TYPES: list[str] = [
        "application/json",
        "application/msword",
        "application/pdf",
        "application/vnd.ms-excel",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "image/bmp",
        "image/gif",
        "image/jpeg",
        "image/png",
        "image/webp",
        "text/csv",
        "text/markdown",
        "text/plain",
    ]

    RUN_LOG_ON: bool = True
    DAILY_TASK_TRIGGER_TIME: str = "00:30:00"
    ATTACHMENT_CLEAR_TRIGGER_TIME: str = "00:40:00"

    CAPTCHA_LOGIN_REDIS_PREFIX: str = "login_captcha"
    CAPTCHA_LOGIN_EXPIRE_SECONDS: int = 60 * 5

    # Login / captcha endpoints are rate limited per client IP
    RATE_LIMIT_TIMES: int = 5
    RATE_LIMIT_SECONDS: int = 60

    # Insert missing resource/action rows on startup (add-only, never deletes)
    SYNC_PERMISSIONS_ON_STARTUP: bool = True

    # Features excluded from the dynamic module menu: either they have a
    # handwritten frontend page, or they are infrastructure (logs, attachments)
    # that must not show up as business modules.
    SYSTEM_MODULES: list[str] = [
        "dashboard",
        "system_manager",
        "user",
        "role",
        "position",
        "department",
        "resource",
        "policy",
        "enum",
        "parameter",
        "login_log",
        "operation_log",
        "audit_log",
        "online_user",
        "api_token",
        "attachment_file",
        "job",
        "job_log",
        "menu",
    ]

    # Login and operation logs older than this are deleted by the daily job
    LOG_RETENTION_DAYS: int = 90

    # How long one scheduled run holds its Redis lock. Must exceed the longest
    # expected run; a run that overruns keeps the slot's key until the TTL ends,
    # so the next slot is still free.
    SCHEDULER_LOCK_TTL_SECONDS: int = 300

    # Minimum password length, applied to every password write path
    PASSWORD_MIN_LENGTH: int = 8

    # Field names (case-insensitive) that list filters and sorts must reject,
    # on top of each model's optional ``__query_deny__`` set.
    QUERY_FIELD_DENYLIST: list[str] = ["password"]

    # Upper bound for one row's ``custom_data`` JSON, in bytes.
    CUSTOM_DATA_MAX_BYTES: int = 16384

    # Only read by ``python -m app.cli seed``; the seed refuses to run without it
    INITIAL_ADMIN_PASSWORD: str = ""

    # Operation log masking: keys (case-insensitive) whose values are replaced
    OPERA_LOG_MASK_KEYS: list[str] = [
        "password",
        "new_pwd",
        "old_pwd",
        "token",
        "access_token",
        "refresh_token",
        "captcha",
        "secret",
    ]

    # SMTP (see app/extensions/email.py); SMTP_TLS=true means implicit SSL, port 465
    SMTP_HOST: str = ""
    SMTP_PORT: int = 465
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_TLS: bool = True

    REDIS_HOST: str = os.getenv("REDIS_HOST", "127.0.0.1")
    REDIS_PORT: int = os.getenv("REDIS_PORT", 6379)
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")
    REDIS_DATABASE: int = os.getenv("REDIS_DATABASE", 0)
    REDIS_TIMEOUT: int = 5

    RBAC_PERMISSION_EXCLUDE: list[str] = []
    OPERA_LOG_EXCLUDES: list[str] = [
        "/favicon.ico",
        "/api/auth/login",
        "/api/auth/captcha",
        "/api/notification/stream",
        FASTAPI_DOCS_URL,
        FASTAPI_REDOCS_URL,
        FASTAPI_OPENAPI_URL,
    ]


settings = Settings()
logger.info(f"{settings.ENVIRONMENT=}")
