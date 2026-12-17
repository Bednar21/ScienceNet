"""Serwer API dla testów E2E (Playwright) z KONTROLOWANYMI odpowiedziami „NASA”.

Uruchamiany wyłącznie przez frontend/playwright.config.ts. Za każdym razem tworzy
nową, tymczasową bazę i katalog obrazów — nigdy nie dotyka danych użytkownika.

Scenariusze (fraza -> zachowanie):
  mars      5 stron po 24 wyniki, każda miniatura ~120 ms
  slow      miniatura SLOW-00 trwa 6 s, pozostałe szybko (niezależność kart)
  broken    miniatura BROKEN-00 za pierwszym razem zwraca HTTP 500 (błąd + ponowienie)
  wolne*    samo wyszukiwanie trwa 2 s (szybka zmiana zapytania / anulowanie)
  apollo 11, hubble, jupiter — po 12 wyników
  pozostałe — brak wyników
Tłumacz opisów (MyMemory) to również atrapa: odpowiada po ~400 ms tekstem z przedrostkiem.
"""

from __future__ import annotations

import argparse
import asyncio
import colorsys
import tempfile
from collections import Counter
from pathlib import Path

import httpx
import uvicorn
from alembic import command
from alembic.config import Config

from app.main import create_app
from tests.conftest import make_settings
from tests.fakes import (
    ASSET_HOST,
    FakeNasa,
    FakeTranslator,
    TrackedStream,
    make_png,
    nasa_item,
    search_payload,
)

BACKEND = Path(__file__).resolve().parents[1]


def build_fake() -> FakeNasa:
    fake = FakeNasa()
    for page in range(1, 6):
        ids = [f"MARS-{(page - 1) * 24 + i:03d}" for i in range(24)]
        fake.pages[("mars", page, 24)] = (
            [nasa_item(i, f"Mars — testowe zdjęcie {i}", shuffle_seed=n) for n, i in enumerate(ids)], 110)
    for q, prefix in (("apollo 11", "APOLLO"), ("hubble", "HUBBLE"), ("jupiter", "JUPITER"),
                      ("slow", "SLOW"), ("broken", "BROKEN"), ("wolne", "WOLNE")):
        fake.pages[(q, 1, 24)] = ([nasa_item(f"{prefix}-{i:02d}", f"{prefix.title()} — zdjęcie {i}") for i in range(12)], 12)
    # Długi tytuł bez spacji — sprawdzenie zawijania w kartach.
    long_item = nasa_item("JUPITER-LONG", "Jupiter" + "_bardzo_dlugi_tytul_bez_spacji" * 4)
    fake.pages[("jupiter", 1, 24)][0].append(long_item)

    image_attempts: Counter = Counter()
    palette: dict[str, bytes] = {}

    def png_for(nasa_id: str) -> bytes:
        if nasa_id not in palette:
            hue = (hash(nasa_id) % 360) / 360
            r, g, b = colorsys.hsv_to_rgb(hue, 0.55, 0.8)
            palette[nasa_id] = make_png(160, 120, (int(r * 255), int(g * 255), int(b * 255)))
        return palette[nasa_id]

    def image_handler(request: httpx.Request) -> httpx.Response:
        parts = request.url.path.split("/")  # /image/{nasa_id}/{file}
        nasa_id = parts[2] if len(parts) > 2 else "x"
        image_attempts[nasa_id] += 1
        if nasa_id == "BROKEN-00" and image_attempts[nasa_id] == 1:
            return httpx.Response(500, text="błąd testowy")
        delay = 6.0 if nasa_id == "SLOW-00" else 0.12
        png = png_for(nasa_id)
        return httpx.Response(200, headers={"Content-Type": "image/png", "Content-Length": str(len(png))},
                              stream=TrackedStream([png[: len(png) // 2], png[len(png) // 2 :]], delay=delay / 2))

    fake.image_handler = image_handler

    original = fake.handle

    async def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == "images-api.nasa.gov" and request.url.path == "/search":
            q = request.url.params.get("q")
            if q and q.startswith("wolne"):
                await asyncio.sleep(2.0)
                fake.calls["search"] += 1
                return httpx.Response(200, json=search_payload(fake.pages[("wolne", 1, 24)][0], 12))
            if q == "mars" and request.url.params.get("year_start"):
                fake.calls["search"] += 1
                return httpx.Response(200, json=search_payload(fake.pages[("apollo 11", 1, 24)][0][:3], 3))
        return await original(request)

    fake.handle = handle  # type: ignore[method-assign]
    assert ASSET_HOST
    return fake


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--frontend-origin", default="http://127.0.0.1:3100")
    args = parser.parse_args()

    data_dir = Path(tempfile.mkdtemp(prefix="sciencenet-e2e "))
    settings = make_settings(data_dir, frontend_origins=args.frontend_origin, api_port=args.port)
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", settings.sync_database_url.replace("%", "%%"))
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")

    fake = build_fake()
    translator = FakeTranslator(prefix="Tłumaczenie testowe: ", delay=0.4)
    app = create_app(settings, nasa_transport=fake.transport(),
                     translate_transport=translator.transport(), log_to_file=False)
    print(f"[E2E] tymczasowa baza: {data_dir}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
