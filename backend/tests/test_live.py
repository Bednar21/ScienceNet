"""T09: próba na żywo z PRAWDZIWYM API NASA i rzeczywistym plikiem obrazu.

Uruchamiana osobno:  pytest -m live   (albo TEST.cmd -Live)
Używa odrębnej, tymczasowej bazy — nie dotyka bazy użytkownika ani bazy demonstracyjnej.
Wynik zapisuje do docs/wyniki/test_na_zywo.json.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from app.main import create_app
from tests.conftest import db_count, make_settings, migrate

RESULT_FILE = Path(__file__).resolve().parents[2] / "docs" / "wyniki" / "test_na_zywo.json"


@pytest.mark.live
async def test_live_nasa_search_and_thumbnail(tmp_path):
    data_dir = tmp_path / "baza na żywo"
    settings = make_settings(data_dir, nasa_backoff_seconds=1.0)
    migrate(settings)
    params = {"q": "Mars", "page": 1, "page_size": 24}
    record: dict = {"data": datetime.now(UTC).isoformat(), "parametry": params, "kroki": []}
    try:
        app = create_app(settings, log_to_file=False)  # prawdziwy transport sieciowy
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://live") as c:
                r1 = await c.get("/api/search", params=params)
                assert r1.status_code == 200, r1.text
                b1 = r1.json()
                record["kroki"].append({"zapytanie": "Mars", "source": b1["source"], "total_hits": b1["total_hits"],
                                        "liczba_pozycji": len(b1["items"]), "cached_at": b1["cached_at"]})
                assert b1["source"] == "nasa" and b1["items"]
                nasa_requests = app.state.nasa.search_requests

                r2 = await c.get("/api/search", params={**params, "q": "  MARS  "})
                b2 = r2.json()
                record["kroki"].append({"zapytanie": "  MARS  ", "source": b2["source"],
                                        "dodatkowe_wywolania_nasa_search": app.state.nasa.search_requests - nasa_requests})
                assert b2["source"] == "database"
                assert [i["nasa_id"] for i in b2["items"]] == [i["nasa_id"] for i in b1["items"]]
                assert app.state.nasa.search_requests == nasa_requests

                first = b1["items"][0]
                t1 = await c.get(first["thumb_url"])
                t2 = await c.get(first["thumb_url"])
                record["przykladowy_nasa_id"] = first["nasa_id"]
                record["tytul"] = first["title"]
                record["miniatura"] = {
                    "pierwsze_zadanie": {"status": t1.status_code, "content_type": t1.headers.get("content-type"),
                                         "bajty": len(t1.content), "zrodlo": t1.headers.get("x-sciencenet-image-source")},
                    "drugie_zadanie": {"status": t2.status_code, "bajty": len(t2.content),
                                       "zrodlo": t2.headers.get("x-sciencenet-image-source")},
                }
                assert t1.status_code == 200 and t1.headers["content-type"].startswith("image/")
                assert t1.content[:3] == b"\xff\xd8\xff" or t1.content[:4] == b"\x89PNG"
                assert t1.headers["x-sciencenet-image-source"] == "nasa-stream"
                assert t2.headers["x-sciencenet-image-source"] == "disk" and t2.content == t1.content
        record["zdjec_w_bazie"] = db_count(data_dir, "images")
        record["wynik"] = "ZALICZONY"
    except BaseException as exc:
        record["wynik"] = "NIEUDANY"
        record["blad"] = f"{type(exc).__name__}: {exc}"[:500]
        raise
    finally:
        RESULT_FILE.parent.mkdir(parents=True, exist_ok=True)
        RESULT_FILE.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
