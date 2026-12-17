"""Fabryka aplikacji FastAPI.

Uruchomienie: uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
Testy przekazują własne Settings (tymczasowa baza) i kontrolowany transport HTTP do NASA.
Aplikacja użytkowa zawsze używa prawdziwego transportu sieciowego.
"""

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .api.routes import router
from .config import Settings, get_settings
from .db import create_engine, create_sessionmaker
from .errors import install_error_handlers
from .nasa.client import NasaClient
from .services.image_service import ImageService
from .services.search_service import SearchService
from .services.translation_service import TranslationService
from .translation.client import TranslatorClient

LOG_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def setup_logging(settings: Settings, to_file: bool = True) -> None:
    logger = logging.getLogger("sciencenet")
    logger.setLevel(logging.INFO)
    if getattr(logger, "_sciencenet_configured", None) == str(settings.log_dir):
        return
    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()
    fmt = logging.Formatter(LOG_FORMAT)
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)
    logger.addHandler(console)
    if to_file:
        settings.log_dir.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(settings.log_dir / "backend.log", encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    logger.propagate = False
    logger._sciencenet_configured = str(settings.log_dir)  # type: ignore[attr-defined]


def create_app(
    settings: Settings | None = None,
    *,
    nasa_transport: httpx.AsyncBaseTransport | None = None,
    translate_transport: httpx.AsyncBaseTransport | None = None,
    log_to_file: bool = True,
) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings, to_file=log_to_file)
    log = logging.getLogger("sciencenet")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        settings.image_cache_dir.mkdir(parents=True, exist_ok=True)
        engine = create_engine(settings.database_url)
        sessionmaker = create_sessionmaker(engine)
        nasa = NasaClient(settings, transport=nasa_transport)
        app.state.settings = settings
        app.state.engine = engine
        app.state.sessionmaker = sessionmaker
        app.state.nasa = nasa
        app.state.search_service = SearchService(sessionmaker, nasa, settings)
        app.state.image_service = ImageService(sessionmaker, nasa, settings)
        translator = TranslatorClient(settings, transport=translate_transport)
        app.state.translation_service = TranslationService(sessionmaker, translator, settings)
        removed = app.state.image_service.cleanup_partials()
        log.info("ScienceNet API %s start: baza=%s obrazy=%s (usunięto %d plików .part)",
                 __version__, settings.database_path, settings.image_cache_dir, removed)
        try:
            yield
        finally:
            await nasa.aclose()
            await translator.aclose()
            await engine.dispose()
            log.info("ScienceNet API zatrzymane")

    app = FastAPI(
        title="ScienceNet API",
        version=__version__,
        description=(
            "Lokalny portal naukowy: wyszukiwanie w NASA Image and Video Library z trwałą "
            "pamięcią wyników w SQLite, strumieniowanie obrazów, tłumaczenie opisów na polski "
            "(MyMemory, pamiętane w SQLite) i biblioteka wpisów (CRUD). "
            "Projekt edukacyjny — niepowiązany oficjalnie z NASA."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
        expose_headers=["X-ScienceNet-Source", "X-ScienceNet-Image-Source"],
    )
    install_error_handlers(app)
    app.include_router(router)
    return app
