"""Wspólne fiksury: każda próba dostaje własną, tymczasową bazę i katalog obrazów."""

from __future__ import annotations

import sqlite3
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config

from app.config import Settings
from app.main import create_app
from tests.fakes import FakeNasa, FakeTranslator

BACKEND_DIR = Path(__file__).resolve().parents[1]


def make_settings(data_dir: Path, **overrides) -> Settings:
    values = dict(
        data_dir=data_dir,
        log_dir=data_dir / "logs",
        nasa_backoff_seconds=0.01,
        translate_backoff_seconds=0.01,
        nasa_max_retries=2,
        frontend_origins="http://127.0.0.1:3000",
    )
    values.update(overrides)
    return Settings(_env_file=None, **values)


def migrate(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic").replace("%", "%%"))
    cfg.set_main_option("sqlalchemy.url", settings.sync_database_url.replace("%", "%%"))
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    # Spacja i polski znak w ścieżce celowo — jak na komputerze użytkownika.
    d = tmp_path / "dane testowe ś"
    d.mkdir()
    return d


@pytest.fixture
def fake() -> FakeNasa:
    return FakeNasa()


@pytest.fixture
def translator() -> FakeTranslator:
    return FakeTranslator()


AppFactory = Callable[..., "asynccontextmanager[httpx.AsyncClient]"]


@pytest.fixture
def app_client(data_dir: Path, fake: FakeNasa, translator: FakeTranslator):
    """Fabryka klientów: `async with app_client() as c:` — kolejne wywołanie z tą samą
    bazą symuluje restart backendu."""

    migrate(make_settings(data_dir))

    @asynccontextmanager
    async def factory(nasa: FakeNasa | None = None, **overrides) -> AsyncIterator[httpx.AsyncClient]:
        settings = make_settings(data_dir, **overrides)
        app = create_app(settings, nasa_transport=(nasa or fake).transport(),
                         translate_transport=translator.transport(), log_to_file=False)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver"
            ) as client:
                client.app = app  # type: ignore[attr-defined]
                yield client

    return factory


def db_count(data_dir: Path, table: str) -> int:
    with sqlite3.connect(data_dir / "sciencenet.db") as conn:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def db_exec(data_dir: Path, sql: str, params: tuple = ()) -> list[tuple]:
    with sqlite3.connect(data_dir / "sciencenet.db") as conn:
        rows = conn.execute(sql, params).fetchall()
        conn.commit()
        return rows
