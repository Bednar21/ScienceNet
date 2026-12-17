"""Kontrolowane odpowiedzi „NASA” dla testów automatycznych.

Używane WYŁĄCZNIE w testach (pytest i serwer E2E). Aplikacja użytkowa zawsze łączy
się z prawdziwym API NASA.
"""

from __future__ import annotations

import asyncio
import json
import random
import struct
import threading
import zlib
from collections import Counter
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from urllib.parse import parse_qs

import httpx

ASSET_HOST = "images-assets.nasa.gov"


def make_png(width: int = 64, height: int = 40, color: tuple[int, int, int] = (40, 90, 160)) -> bytes:
    """Poprawny plik PNG generowany bez zewnętrznych bibliotek."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    row = b"\x00" + bytes(color) * width
    raw = row * height
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def nasa_item(nasa_id: str, title: str | None = None, *, shuffle_seed: int = 0, **extra) -> dict:
    base = f"https://{ASSET_HOST}/image/{nasa_id}/{nasa_id}"
    links = [
        {"href": f"{base}~orig.tif", "rel": "canonical", "render": "image"},
        {"href": f"{base}~medium.jpg", "rel": "alternate", "render": "image"},
        {"href": f"{base}~thumb.jpg", "rel": "preview", "render": "image"},
        {"href": f"{base}~small.jpg", "rel": "alternate", "render": "image"},
        {"href": f"{base}~large.jpg", "rel": "alternate", "render": "image"},
    ]
    random.Random(shuffle_seed).shuffle(links)  # kolejność wariantów nie jest stała
    data = {
        "nasa_id": nasa_id,
        "title": title or f"Zdjęcie {nasa_id}",
        "media_type": "image",
        "center": "JPL",
        "date_created": "2020-01-01T00:00:00Z",
        "description": f"Opis <b>{nasa_id}</b>",
        "keywords": ["Mars", "Test"],
        "photographer": "NASA/JPL",
    }
    data.update(extra)
    return {"href": f"https://{ASSET_HOST}/image/{nasa_id}/collection.json", "data": [data], "links": links}


def search_payload(items: list[dict], total_hits: int) -> dict:
    return {"collection": {"version": "1.1", "items": items, "metadata": {"total_hits": total_hits}}}


class TrackedStream(httpx.AsyncByteStream):
    """Strumień bajtów z kontrolą tempa i rejestracją zamknięcia."""

    def __init__(
        self,
        chunks: list[bytes],
        *,
        gate: threading.Event | None = None,
        gate_after: int = 1,
        delay: float = 0.0,
        fail_after: int | None = None,
    ) -> None:
        self.chunks = chunks
        self.gate = gate
        self.gate_after = gate_after
        self.delay = delay
        self.fail_after = fail_after
        self.sent = 0
        self.finished = False
        self.closed = threading.Event()

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for i, c in enumerate(self.chunks):
            if self.fail_after is not None and i >= self.fail_after:
                raise httpx.ReadError("zerwane połączenie (test)")
            if self.gate is not None and i >= self.gate_after:
                while not self.gate.is_set():  # noqa: ASYNC110 (threading.Event z innego wątku)
                    await asyncio.sleep(0.01)
            if self.delay:
                await asyncio.sleep(self.delay)
            self.sent += 1
            yield c
        self.finished = True

    async def aclose(self) -> None:
        self.closed.set()


@dataclass
class FakeNasa:
    """Router żądań do „NASA” z licznikami wywołań."""

    pages: dict[tuple[str, int, int], tuple[list[dict], int]] = field(default_factory=dict)
    default_total: int = 0
    calls: Counter = field(default_factory=Counter)
    requests: list[httpx.Request] = field(default_factory=list)
    search_behaviour: list[Callable[[httpx.Request], httpx.Response]] = field(default_factory=list)
    image_handler: Callable[[httpx.Request], httpx.Response] | None = None
    search_delay: float = 0.0
    offline: bool = False
    png: bytes = field(default_factory=make_png)

    def add_page(self, query: str, page: int, page_size: int, ids: list[str], total: int) -> None:
        items = [nasa_item(i, shuffle_seed=n) for n, i in enumerate(ids)]
        self.pages[(query, page, page_size)] = (items, total)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    async def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host = request.url.host
        path = request.url.path
        if self.offline:
            self.calls["offline"] += 1
            raise httpx.ConnectError("brak sieci (test)", request=request)
        if host == "images-api.nasa.gov" and path == "/search":
            self.calls["search"] += 1
            if self.search_delay:
                await asyncio.sleep(self.search_delay)
            if self.search_behaviour:
                return self.search_behaviour.pop(0)(request)
            qs = parse_qs(request.url.query.decode())
            key = (qs["q"][0], int(qs["page"][0]), int(qs["page_size"][0]))
            items, total = self.pages.get(key, ([], self.default_total))
            return httpx.Response(200, json=search_payload(items, total))
        if host == "images-api.nasa.gov" and path.startswith("/asset/"):
            self.calls["asset"] += 1
            nasa_id = path.removeprefix("/asset/")
            base = f"http://{ASSET_HOST}/image/{nasa_id}/{nasa_id}"
            return httpx.Response(200, json={"collection": {"items": [
                {"href": f"{base}~orig.jpg"}, {"href": f"{base}~thumb.jpg"},
                {"href": f"{base}~medium.jpg"}, {"href": f"http://{ASSET_HOST}/image/{nasa_id}/metadata.json"},
            ]}})
        if host == ASSET_HOST:
            self.calls["image"] += 1
            if self.image_handler is not None:
                return self.image_handler(request)
            return httpx.Response(200, headers={"Content-Type": "image/png"}, content=self.png)
        self.calls["other"] += 1
        return httpx.Response(599, text="nieoczekiwany host w teście")


def json_response(status: int, body: object | str, headers: dict | None = None):
    def make(_: httpx.Request) -> httpx.Response:
        if isinstance(body, str):
            return httpx.Response(status, text=body, headers=headers)
        return httpx.Response(status, content=json.dumps(body).encode(), headers={
            "Content-Type": "application/json", **(headers or {})})
    return make


def raise_exc(exc_type: type[Exception]):
    def make(request: httpx.Request) -> httpx.Response:
        raise exc_type("błąd testowy", request=request)
    return make


TRANSLATE_HOST = "api.mymemory.translated.net"


@dataclass
class FakeTranslator:
    """Kontrolowany „serwis tłumaczeń” (MyMemory) — wyłącznie dla testów.

    Domyślnie zwraca tekst z przedrostkiem `prefix`; `behaviour` pozwala podać kolejne
    odpowiedzi (błędy, limit dzienny), a `delay` spowalnia każdą odpowiedź."""

    prefix: str = "PL: "
    calls: Counter = field(default_factory=Counter)
    queries: list[str] = field(default_factory=list)
    requests: list[httpx.Request] = field(default_factory=list)
    behaviour: list[Callable[[httpx.Request], httpx.Response]] = field(default_factory=list)
    delay: float = 0.0
    offline: bool = False

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    async def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != TRANSLATE_HOST or request.url.path != "/get":
            self.calls["other"] += 1
            return httpx.Response(599, text="nieoczekiwany adres w teście tłumaczeń")
        self.calls["translate"] += 1
        self.requests.append(request)
        if self.offline:
            raise httpx.ConnectError("brak sieci (test)", request=request)
        if self.delay:
            await asyncio.sleep(self.delay)
        q = request.url.params.get("q", "")
        self.queries.append(q)
        if self.behaviour:
            return self.behaviour.pop(0)(request)
        return httpx.Response(200, json=mymemory_payload(self.prefix + q))


def mymemory_payload(text: str, status: int = 200, *, quota_finished: bool = False) -> dict:
    return {
        "responseData": {"translatedText": text, "match": 0.85},
        "quotaFinished": quota_finished,
        "responseDetails": "" if status == 200 else text,
        "responseStatus": status,
    }
