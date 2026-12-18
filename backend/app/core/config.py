"""Application settings loaded from environment variables (prefix MIHWAR_).

No secret has a default value: the application refuses to start without them.
"""
from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_VERSION = "2.0.0"
KNOWN_EXAMPLE_PASSWORDS = {"Temp-Start-2026", "change-me", "Admin-Pass-2026"}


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
    # Set only when running without Nginx (Windows native mode): the backend then serves the frontend.
    frontend_dir: str | None = None
    upload_max_mb: int = 20

    @field_validator("environment")
    @classmethod
    def _env(cls, v: str) -> str:
        if v not in {"development", "production", "test"}:
            raise ValueError("environment must be development, production or test")
        return v

    @model_validator(mode="after")
    def _production_safety(self):
        """In production refuse to start with example secrets, default passwords or insecure cookies."""
        if self.environment != "production":
            return self
        problems = []
        if self.secret_key.lower().startswith("change-me") or len(set(self.secret_key)) < 10:
            problems.append("MIHWAR_SECRET_KEY must be a long random value")
        if "change-me" in self.database_url or "devpass" in self.database_url:
            problems.append("POSTGRES_PASSWORD must be changed from the example value")
        if not self.cookie_secure:
            problems.append("MIHWAR_COOKIE_SECURE must be true (HTTPS) in production")
        if self.initial_admin_password and self.initial_admin_password in KNOWN_EXAMPLE_PASSWORDS:
            problems.append("MIHWAR_INITIAL_ADMIN_PASSWORD must not be the example value")
        if problems:
            raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
