"""Konfiguracja aplikacji.

Wartości pochodzą kolejno z: zmiennych środowiskowych z prefiksem SCIENCENET_,
pliku .env w katalogu głównym projektu, a na końcu z wartości domyślnych poniżej.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> katalog główny projektu to dwa poziomy wyżej niż backend/
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SCIENCENET_",
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Dane lokalne (poza katalogami kompilacji) ---
    data_dir: Path = Field(default=PROJECT_ROOT / "data")
    log_dir: Path = Field(default=PROJECT_ROOT / "logs")

    # --- Sieć lokalna ---
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    frontend_origins: str = "http://127.0.0.1:3000,http://localhost:3000"

    # --- NASA Image and Video Library ---
    nasa_api_base: str = "https://images-api.nasa.gov"
    nasa_asset_hosts: str = "images-assets.nasa.gov"
    nasa_timeout_seconds: float = 15.0
    nasa_connect_timeout_seconds: float = 5.0
    nasa_max_retries: int = Field(default=2, ge=0, le=5)
    nasa_retry_after_max_seconds: float = 10.0
    nasa_backoff_seconds: float = 0.5

    # --- Obrazy ---
    image_max_bytes: int = 25 * 1024 * 1024
    image_timeout_seconds: float = 30.0
    image_lock_wait_seconds: float = 20.0

    # --- Pamięć wyszukiwania ---
    empty_result_ttl_minutes: int = 15

    @field_validator("data_dir", "log_dir", mode="after")
    @classmethod
    def _absolute(cls, value: Path) -> Path:
        # Ścieżki względne liczymy od katalogu głównego projektu, a nie od
        # bieżącego katalogu procesu (START.cmd może być wywołany z dowolnego miejsca).
        return value if value.is_absolute() else (PROJECT_ROOT / value).resolve()

    @property
    def database_path(self) -> Path:
        return self.data_dir / "sciencenet.db"

    @property
    def image_cache_dir(self) -> Path:
        return self.data_dir / "images"

    @property
    def database_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.database_path.as_posix()}"

    @property
    def sync_database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]

    @property
    def allowed_asset_hosts(self) -> frozenset[str]:
        return frozenset(h.strip().lower() for h in self.nasa_asset_hosts.split(",") if h.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
