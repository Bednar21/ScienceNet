"""T04: pełny CRUD biblioteki przez API, trwałość po restarcie, rozdział od danych NASA."""

from __future__ import annotations

import asyncio

from tests.conftest import db_count, db_exec
from tests.fakes import FakeNasa


async def _seed(c, fake: FakeNasa) -> list[dict]:
    fake.add_page("mars", 1, 24, ["M-1", "M-2", "M-3"], total=3)
    return (await c.get("/api/search", params={"q": "mars"})).json()["items"]


async def test_t04_crud_full_cycle(app_client, fake, data_dir):
    async with app_client() as c:
        imgs = await _seed(c, fake)
        # CREATE
        r = await c.post("/api/entries", json={
            "title": "  Krater   Jezero ", "description": "Delta rzeki", "note": "do referatu",
            "tags": ["Mars", "geologia", "mars"], "image_id": imgs[0]["id"],
        })
        assert r.status_code == 201, r.text
        e = r.json()
        assert e["title"] == "Krater Jezero"
        assert e["tags"] == ["geologia", "mars"]
        assert e["image"]["nasa_id"] == "M-1"
        assert e["created_at"] == e["updated_at"]
        eid = e["id"]
        # READ
        r = await c.get(f"/api/entries/{eid}")
        assert r.status_code == 200 and r.json()["note"] == "do referatu"
        lst = (await c.get("/api/entries")).json()
        assert lst["total"] == 1
        assert (await c.get("/api/entries", params={"q": "jezero"})).json()["total"] == 1
        assert (await c.get("/api/entries", params={"q": "brak"})).json()["total"] == 0
        assert (await c.get("/api/entries", params={"tag": "GEOLOGIA"})).json()["total"] == 1
        assert (await c.get("/api/entries", params={"tag": "inne"})).json()["total"] == 0
        assert (await c.get("/api/entries", params={"q": "100%"})).json()["total"] == 0
        assert (await c.get("/api/tags")).json() == [{"name": "geologia", "count": 1}, {"name": "mars", "count": 1}]
        # UPDATE
        await asyncio.sleep(0.01)
        r = await c.patch(f"/api/entries/{eid}", json={"note": "zmieniona", "image_id": imgs[1]["id"], "tags": ["delta"]})
        assert r.status_code == 200
        u = r.json()
        assert u["note"] == "zmieniona" and u["title"] == "Krater Jezero"
        assert u["image"]["nasa_id"] == "M-2" and u["tags"] == ["delta"]
        assert u["updated_at"] > u["created_at"]
        assert (await c.get("/api/tags")).json() == [{"name": "delta", "count": 1}]
        r = await c.patch(f"/api/entries/{eid}", json={"description": ""})
        assert r.json()["description"] is None
        # DELETE
        assert (await c.delete(f"/api/entries/{eid}")).status_code == 204
        assert (await c.get(f"/api/entries/{eid}")).status_code == 404
        assert (await c.delete(f"/api/entries/{eid}")).status_code == 404
        assert (await c.patch(f"/api/entries/{eid}", json={"note": "x"})).status_code == 404
        # Dane NASA nietknięte
        assert db_count(data_dir, "images") == 3
        assert db_count(data_dir, "search_page_items") == 3
        assert (await c.get("/api/search", params={"q": "mars"})).json()["source"] == "database"
        assert db_count(data_dir, "tags") == 0


async def test_t04_persistence_after_restart(app_client, fake):
    async with app_client() as c:
        imgs = await _seed(c, fake)
        eid = (await c.post("/api/entries", json={"title": "Trwały", "image_id": imgs[2]["id"]})).json()["id"]
        await c.patch(f"/api/entries/{eid}", json={"title": "Trwały po edycji"})
    async with app_client(nasa=FakeNasa(offline=True)) as c:  # restart, bez sieci
        r = await c.get(f"/api/entries/{eid}")
        assert r.status_code == 200 and r.json()["title"] == "Trwały po edycji"


async def test_t04_nonexistent_image_and_validation(app_client, fake):
    async with app_client() as c:
        imgs = await _seed(c, fake)
        r = await c.post("/api/entries", json={"title": "X", "image_id": 99999})
        assert r.status_code == 422 and r.json()["errors"][0]["field"] == "image_id"
        eid = (await c.post("/api/entries", json={"title": "X", "image_id": imgs[0]["id"]})).json()["id"]
        r = await c.patch(f"/api/entries/{eid}", json={"image_id": 99999})
        assert r.status_code == 422
        assert (await c.get(f"/api/entries/{eid}")).json()["image"]["nasa_id"] == "M-1"  # bez zmian

        cases = [
            {"title": "", "image_id": imgs[0]["id"]},
            {"title": "   ", "image_id": imgs[0]["id"]},
            {"title": "a" * 201, "image_id": imgs[0]["id"]},
            {"title": "ok", "note": "n" * 5001, "image_id": imgs[0]["id"]},
            {"title": "ok", "tags": ["t" * 41], "image_id": imgs[0]["id"]},
            {"title": "ok", "tags": [f"t{i}" for i in range(21)], "image_id": imgs[0]["id"]},
            {"title": "ok"},
            {"title": "ok", "image_id": imgs[0]["id"], "hack": 1},
            {"image_id": imgs[0]["id"]},
        ]
        for body in cases:
            r = await c.post("/api/entries", json=body)
            assert r.status_code == 422, body
            assert r.json()["code"] == "validation_error"
        for body in ({"title": None}, {"title": "  "}, {"image_id": None}, {"title": "b" * 201}):
            assert (await c.patch(f"/api/entries/{eid}", json=body)).status_code == 422, body
        assert (await c.get("/api/entries/abc")).status_code == 422
        assert (await c.get("/api/entries/123456")).status_code == 404


async def test_t04_image_cannot_be_deleted_while_referenced(app_client, fake, data_dir):
    async with app_client() as c:
        imgs = await _seed(c, fake)
        await c.post("/api/entries", json={"title": "X", "image_id": imgs[0]["id"]})
    # Klucz obcy RESTRICT chroni zdjęcie użyte we wpisie (PRAGMA foreign_keys=ON).
    import sqlite3

    import pytest

    with pytest.raises(sqlite3.IntegrityError):
        with sqlite3.connect(data_dir / "sciencenet.db") as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("DELETE FROM images WHERE id = ?", (imgs[0]["id"],))
    assert db_exec(data_dir, "SELECT COUNT(*) FROM images")[0][0] == 3


async def test_images_endpoints(app_client, fake):
    async with app_client() as c:
        imgs = await _seed(c, fake)
        r = await c.get(f"/api/images/{imgs[0]['id']}")
        assert r.status_code == 200 and r.json()["nasa_id"] == "M-1"
        assert (await c.get("/api/images/999")).status_code == 404
        lst = (await c.get("/api/images", params={"q": "m-2"})).json()
        assert lst["total"] == 1 and lst["items"][0]["nasa_id"] == "M-2"


async def test_health_and_openapi(app_client):
    async with app_client() as c:
        h = (await c.get("/health")).json()
        assert h == {"status": "ok", "database": "ok", "schema_revision": "0002_translations", "version": "1.0.0"}
        spec = (await c.get("/openapi.json")).json()
        for path in ["/api/search", "/api/entries", "/api/entries/{entry_id}", "/api/images/{image_id}/content",
                     "/api/images/{image_id}/translation"]:
            assert path in spec["paths"]
        assert (await c.get("/docs")).status_code == 200


async def test_cors_only_for_frontend_origin(app_client):
    async with app_client() as c:
        ok = await c.get("/health", headers={"Origin": "http://127.0.0.1:3000"})
        assert ok.headers.get("access-control-allow-origin") == "http://127.0.0.1:3000"
        bad = await c.get("/health", headers={"Origin": "http://evil.example"})
        assert "access-control-allow-origin" not in bad.headers
