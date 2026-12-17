"""T05: strumieniowanie obrazów, zapis atomowy, odczyt z dysku, bezpieczeństwo adresów.

Testy strumieniowania używają PRAWDZIWEGO serwera HTTP (Uvicorn w osobnym wątku)
i klienta strumieniowego httpx — ASGITransport buforuje całą odpowiedź, więc nie
nadaje się do wykazania, że pierwsze bajty docierają przed końcem pobierania.
"""

from __future__ import annotations

import asyncio
import json
import socket
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from app.main import create_app
from tests.conftest import db_exec, make_settings
from tests.fakes import FakeNasa, FakeTranslator, TrackedStream, make_png, nasa_item, search_payload


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class LiveServer:
    def __init__(self, app) -> None:  # noqa: ANN001
        self.port = _free_port()
        config = uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="warning", lifespan="on")
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def __enter__(self) -> LiveServer:
        self.thread.start()
        deadline = time.time() + 10
        while not self.server.started:
            if time.time() > deadline:
                raise RuntimeError("serwer testowy nie wystartował")
            time.sleep(0.02)
        return self

    def __exit__(self, *exc) -> None:  # noqa: ANN002
        self.server.should_exit = True
        self.thread.join(timeout=10)


def _wait_for(predicate, timeout: float = 5.0) -> bool:  # noqa: ANN001
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


def _cache_files(data_dir: Path) -> list[str]:
    d = data_dir / "images"
    return sorted(p.name for p in d.iterdir()) if d.exists() else []


@pytest.fixture
def live(data_dir, fake):
    from tests.conftest import migrate

    settings = make_settings(data_dir)
    migrate(settings)
    fake.add_page("mars", 1, 24, ["IMG-1", "IMG-2"], total=2)
    app = create_app(settings, nasa_transport=fake.transport(),
                     translate_transport=FakeTranslator().transport(), log_to_file=False)
    with LiveServer(app) as srv:
        with httpx.Client(base_url=srv.url, timeout=10) as c:
            items = c.get("/api/search", params={"q": "mars"}).json()["items"]
            yield srv, c, items


def test_t05_first_bytes_arrive_before_download_finishes(live, fake, data_dir):
    srv, c, items = live
    png = make_png(400, 300, (200, 80, 40))
    chunks = [png[i : i + 1024] for i in range(0, len(png), 1024)]
    assert len(chunks) >= 2
    gate = threading.Event()
    upstream = TrackedStream(chunks, gate=gate, gate_after=1)
    fake.image_handler = lambda req: httpx.Response(
        200, headers={"Content-Type": "image/png", "Content-Length": str(len(png))}, stream=upstream
    )
    url = f"/api/images/{items[0]['id']}/content?variant=thumb"
    with c.stream("GET", url) as r:
        assert r.status_code == 200
        assert r.headers["x-sciencenet-image-source"] == "nasa-stream"
        it = r.iter_raw()
        first = next(it)
        # Pierwsze bajty są u klienta, a źródło wciąż czeka (wysłało tylko 1 porcję).
        assert first == chunks[0][: len(first)]
        assert upstream.sent == 1 and not upstream.finished
        files = _cache_files(data_dir)
        assert not any(f.endswith(".png") and not f.startswith(".") for f in files), files
        assert any(f.endswith(".part") for f in files), "zapis do pliku tymczasowego w trakcie"
        gate.set()
        rest = b"".join(it)
    assert first + rest == png
    assert _wait_for(lambda: upstream.finished and upstream.closed.is_set())
    assert _wait_for(lambda: "00000001-thumb.png" in _cache_files(data_dir))
    assert not any(f.endswith(".part") for f in _cache_files(data_dir))

    # Drugie żądanie: z dysku, bez kontaktu z NASA.
    calls = fake.calls["image"]
    r2 = c.get(url)
    assert r2.status_code == 200 and r2.content == png
    assert r2.headers["x-sciencenet-image-source"] == "disk"
    assert fake.calls["image"] == calls


def test_t05_client_disconnect_removes_partial_file(live, fake, data_dir):
    srv, c, items = live
    png = make_png(300, 200)
    chunks = [png[i : i + 512] for i in range(0, len(png), 512)]
    gate = threading.Event()
    upstream = TrackedStream(chunks, gate=gate, gate_after=1)
    fake.image_handler = lambda req: httpx.Response(
        200, headers={"Content-Type": "image/png", "Content-Length": str(len(png))}, stream=upstream
    )
    url = f"/api/images/{items[1]['id']}/content?variant=thumb"
    with httpx.Client(base_url=srv.url) as other:
        with other.stream("GET", url) as r:
            next(r.iter_raw())
        # Klient przerwał po pierwszej porcji (anulowanie).
    gate.set()
    assert _wait_for(upstream.closed.is_set), "odpowiedź źródłowa musi zostać zamknięta"
    assert _wait_for(lambda: not any(f.endswith(".part") for f in _cache_files(data_dir)))
    assert "00000002-thumb.png" not in _cache_files(data_dir)
    # Blokada została zwolniona: kolejne żądanie pobiera i zapisuje plik normalnie.
    fake.image_handler = None
    r = c.get(url)
    assert r.status_code == 200 and r.headers["x-sciencenet-image-source"] == "nasa-stream"
    assert _wait_for(lambda: "00000002-thumb.png" in _cache_files(data_dir))


def test_t05_upstream_failure_mid_transfer_leaves_no_file(live, fake, data_dir):
    srv, c, items = live
    png = make_png(300, 200)
    chunks = [png[i : i + 512] for i in range(0, len(png), 512)]
    fake.image_handler = lambda req: httpx.Response(
        200, headers={"Content-Type": "image/png", "Content-Length": str(len(png))},
        stream=TrackedStream(chunks, fail_after=2),
    )
    url = f"/api/images/{items[0]['id']}/content?variant=thumb"
    with pytest.raises(httpx.HTTPError):
        with c.stream("GET", url) as r:
            b"".join(r.iter_raw())
    assert _wait_for(lambda: not any(f.endswith(".part") for f in _cache_files(data_dir)))
    assert not any(f.startswith("00000001") for f in _cache_files(data_dir))
    fake.image_handler = None
    assert c.get(url).headers["x-sciencenet-image-source"] == "nasa-stream"  # ponowna próba działa


# ------------------------------------------------- testy przez ASGITransport
async def _seed(c, fake: FakeNasa) -> list[dict]:
    fake.add_page("mars", 1, 24, ["IMG-1", "IMG-2"], total=2)
    return (await c.get("/api/search", params={"q": "mars"})).json()["items"]


async def test_t05_disallowed_host_rejected(app_client, fake, data_dir):
    async with app_client() as c:
        items = await _seed(c, fake)
        evil = json.dumps({"thumb": "https://evil.example.com/x~thumb.jpg"})
        db_exec(data_dir, "UPDATE images SET variants = ? WHERE id = ?", (evil, items[0]["id"]))
        r = await c.get(f"/api/images/{items[0]['id']}/content?variant=thumb")
        assert r.status_code == 502 and r.json()["code"] == "image_forbidden_host"
        assert fake.calls["image"] == 0 and fake.calls["other"] == 0


async def test_t05_redirects_checked(app_client, fake):
    async with app_client() as c:
        items = await _seed(c, fake)
        fake.image_handler = lambda req: httpx.Response(302, headers={"Location": "https://evil.example.com/a.jpg"})
        r = await c.get(f"/api/images/{items[0]['id']}/content?variant=thumb")
        assert r.status_code == 502 and r.json()["code"] == "image_forbidden_host"
        assert fake.calls["other"] == 0

        fake.image_handler = lambda req: httpx.Response(302, headers={"Location": "http://images-assets.nasa.gov/a.png"})
        r = await c.get(f"/api/images/{items[0]['id']}/content?variant=thumb")
        assert r.status_code == 502, "przekierowanie na HTTP (bez TLS) jest odrzucane"

        png = make_png()

        def handler(req: httpx.Request) -> httpx.Response:
            if req.url.path.endswith("moved.png"):
                return httpx.Response(200, headers={"Content-Type": "image/png"}, content=png)
            return httpx.Response(301, headers={"Location": "/image/IMG-1/moved.png"})

        fake.image_handler = handler
        r = await c.get(f"/api/images/{items[0]['id']}/content?variant=thumb")
        assert r.status_code == 200 and r.content == png


async def test_t05_content_type_and_size_checked(app_client, fake, data_dir):
    async with app_client(image_max_bytes=1000) as c:
        items = await _seed(c, fake)
        fake.image_handler = lambda req: httpx.Response(200, headers={"Content-Type": "text/html"}, content=b"<html>")
        r = await c.get(f"/api/images/{items[0]['id']}/content?variant=thumb")
        assert r.status_code == 502 and r.json()["code"] == "image_bad_content_type"

        fake.image_handler = lambda req: httpx.Response(
            200, headers={"Content-Type": "image/jpeg", "Content-Length": "5000"}, content=b"x" * 5000)
        r = await c.get(f"/api/images/{items[0]['id']}/content?variant=thumb")
        assert r.status_code == 502 and r.json()["code"] == "image_too_large"

        # Brak Content-Length, a strumień przekracza limit -> transfer przerwany, brak pliku.
        fake.image_handler = lambda req: httpx.Response(
            200, headers={"Content-Type": "image/jpeg"}, stream=TrackedStream([b"y" * 600, b"y" * 600]))
        try:
            await c.get(f"/api/images/{items[0]['id']}/content?variant=thumb")
        except Exception:  # noqa: S110 — dopuszczalne zerwanie odpowiedzi
            pass
        assert _cache_files(data_dir) == []

        fake.image_handler = lambda req: httpx.Response(404)
        r = await c.get(f"/api/images/{items[0]['id']}/content?variant=thumb")
        assert r.status_code == 404
        assert (await c.get("/api/images/999/content?variant=thumb")).status_code == 404
        assert (await c.get(f"/api/images/{items[0]['id']}/content?variant=orig")).status_code == 422
        assert (await c.get("/api/images/..%2F..%2Fwin.ini/content")).status_code in (404, 422)


async def test_t05_concurrent_requests_single_download(app_client, fake, data_dir):
    async with app_client() as c:
        items = await _seed(c, fake)
        png = make_png()
        fake.image_handler = lambda req: httpx.Response(
            200, headers={"Content-Type": "image/png"}, stream=TrackedStream([png[:100], png[100:]], delay=0.1))
        url = f"/api/images/{items[0]['id']}/content?variant=preview"
        results = await asyncio.gather(*[c.get(url) for _ in range(4)])
    assert all(r.status_code == 200 and r.content == png for r in results)
    assert fake.calls["image"] == 1
    assert sorted(r.headers["x-sciencenet-image-source"] for r in results) == ["disk"] * 3 + ["nasa-stream"]
    assert _cache_files(data_dir) == ["00000001-preview.png"]


async def test_t05_missing_variants_use_asset_endpoint(app_client, fake, data_dir):
    item = nasa_item("NOLINK-1")
    item["links"] = []
    fake.search_behaviour = [lambda req: httpx.Response(200, json=search_payload([item], 1))]
    async with app_client() as c:
        items = (await c.get("/api/search", params={"q": "nolink"})).json()["items"]
        assert items[0]["thumb_variant"] is None
        r = await c.get(items[0]["thumb_url"])
        assert r.status_code == 200
        assert fake.calls["asset"] == 1
        variants = json.loads(db_exec(data_dir, "SELECT variants FROM images")[0][0])
        assert variants["thumb"].startswith("https://images-assets.nasa.gov/")  # http -> https
        assert (await c.get(f"/api/images/{items[0]['id']}")).json()["preview_variant"] == "medium"


async def test_t05_offline_serves_cached_files_only(app_client, fake):
    async with app_client() as c:
        items = await _seed(c, fake)
        assert (await c.get(items[0]["thumb_url"])).status_code == 200
    async with app_client(nasa=FakeNasa(offline=True)) as c:
        r = await c.get(items[0]["thumb_url"])
        assert r.status_code == 200 and r.headers["x-sciencenet-image-source"] == "disk"
        r = await c.get(items[1]["thumb_url"])
        assert r.status_code == 503 and r.json()["code"] == "image_unavailable"


async def test_t05_startup_removes_stale_partials(app_client, data_dir):
    (data_dir / "images").mkdir(exist_ok=True)
    (data_dir / "images" / ".00000001-thumb.abc.part").write_bytes(b"x")
    async with app_client():
        pass
    assert _cache_files(data_dir) == []
