"""Application settings loaded from environment variables (prefix MIHWAR_).

No secret has a default value: the application refuses to start without them.
"""
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_VERSION = "0.5.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MIHWAR_", env_file=".env", extra="ignore")

    environment: str = "development"  # development | production | test
    database_url: str
    secret_key: str = Field(min_length=32)

    # Cookies / sessions
    cookie_secure: bool = False
    session_cookie_name: str = "mihwar_session"
    csrf_cookie_name: str = "mihwar_csrf"
    session_idle_minutes: int = 30
    session_max_hours: int = 12

    # Login throttling
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    login_ip_max_failures: int = 30

    # Password policy
    password_min_length: int = 10

    # Display
    display_timezone: str = "Asia/Dubai"

    # Bootstrap administrator (used only when the users table is empty)
    initial_admin_username: str = "admin"
    initial_admin_password: str | None = None
    initial_admin_full_name: str = "مدير النظام"

    storage_dir: str = "/app/storage"
    upload_max_mb: int = 20

    @field_validator("environment")
    @classmethod
    def _env(cls, v: str) -> str:
        if v not in {"development", "production", "test"}:
            raise ValueError("environment must be development, production or test")
        return v

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
