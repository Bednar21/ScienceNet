"""T01–T03: wyszukiwanie, pamięć w SQLite, odporność na błędy NASA."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from app.nasa.client import parse_retry_after
from app.nasa.parsing import extract_variants, normalize_asset_url, parse_search
from app.services.search_service import build_params, normalize_query
from tests.conftest import db_count, db_exec
from tests.fakes import FakeNasa, json_response, nasa_item, raise_exc, search_payload

MARS_IDS = [f"MARS-{i:03d}" for i in range(24)]


def setup_mars(fake: FakeNasa) -> None:
    fake.add_page("mars", 1, 24, MARS_IDS, total=500)


# ---------------------------------------------------------------- T01
async def test_t01_first_search_from_nasa_then_database(app_client, fake, data_dir):
    setup_mars(fake)
    assert db_count(data_dir, "search_pages") == 0  # pusta baza

    async with app_client() as c:
        r1 = await c.get("/api/search", params={"q": "Mars"})
        assert r1.status_code == 200
        b1 = r1.json()
        assert b1["source"] == "nasa"
        assert fake.calls["search"] == 1
        assert [i["nasa_id"] for i in b1["items"]] == MARS_IDS
        assert b1["total_hits"] == 500 and b1["page"] == 1 and b1["page_size"] == 24
        assert r1.headers["cache-control"] == "no-store"
        assert db_count(data_dir, "images") == 24
        assert db_count(data_dir, "search_page_items") == 24

        r2 = await c.get("/api/search", params={"q": "  MARS  "})
        b2 = r2.json()
        assert b2["source"] == "database"
        assert [i["nasa_id"] for i in b2["items"]] == [i["nasa_id"] for i in b1["items"]]
        assert b2["cached_at"] == b1["cached_at"]
        assert fake.calls["search"] == 1, "drugie wyszukiwanie nie może pytać NASA"
        assert b2["query"] == "mars"


async def test_t01_result_fields_and_local_image_urls(app_client, fake):
    setup_mars(fake)
    async with app_client() as c:
        item = (await c.get("/api/search", params={"q": "mars"})).json()["items"][0]
    assert item["thumb_url"] == f"/api/images/{item['id']}/content?variant=thumb"
    assert item["preview_url"].endswith("variant=preview")
    assert item["thumb_variant"] == "thumb" and item["preview_variant"] == "medium"
    assert item["nasa_url"] == "https://images.nasa.gov/details/MARS-000"
    assert item["description"] == "Opis <b>MARS-000</b>"  # tekst, bez interpretacji HTML
    assert "images-assets" not in str(item)  # klient nie dostaje adresów NASA do pobrania


# ---------------------------------------------------------------- T02
async def test_t02_restart_offline_keeps_saved_pages(app_client, fake, data_dir):
    setup_mars(fake)
    async with app_client() as c:
        first = (await c.get("/api/search", params={"q": "mars"})).json()
    images_before = db_count(data_dir, "images")

    offline = FakeNasa(offline=True)
    async with app_client(nasa=offline) as c:  # „restart” z tą samą bazą, bez dostępu do NASA
        again = await c.get("/api/search", params={"q": "MARS"})
        assert again.status_code == 200
        assert again.json()["source"] == "database"
        assert [i["nasa_id"] for i in again.json()["items"]] == [i["nasa_id"] for i in first["items"]]
        assert offline.calls["offline"] == 0

        new = await c.get("/api/search", params={"q": "jupiter"})
        assert new.status_code == 503
        body = new.json()
        assert body["code"] == "nasa_unavailable"
        assert "Zapisane wcześniej wyniki nadal działają" in body["detail"]
        assert offline.calls["offline"] == 3  # 1 + 2 ponowienia (błąd przejściowy)

    assert db_count(data_dir, "images") == images_before
    assert db_count(data_dir, "search_pages") == 1


# ---------------------------------------------------------------- T03
async def test_t03_distinct_keys_and_deduplication(app_client, fake, data_dir):
    fake.add_page("mars", 1, 24, MARS_IDS, total=500)
    fake.add_page("mars", 2, 24, [f"MARS-{i:03d}" for i in range(12, 36)], total=500)
    fake.add_page("mars", 1, 10, MARS_IDS[:10], total=500)
    async with app_client() as c:
        assert (await c.get("/api/search", params={"q": "mars"})).json()["source"] == "nasa"
        assert (await c.get("/api/search", params={"q": "mars", "page": 2})).json()["source"] == "nasa"
        assert (await c.get("/api/search", params={"q": "mars", "page_size": 10})).json()["source"] == "nasa"
        r = await c.get("/api/search", params={"q": "mars", "year_start": 2000})
        assert r.json()["source"] == "nasa"
        r = await c.get("/api/search", params={"q": "mars", "year_start": 2000, "year_end": 2010})
        assert r.json()["source"] == "nasa"
        assert fake.calls["search"] == 5
        for params in ({"q": "mars"}, {"q": "mars", "page": 2}, {"q": "mars", "page_size": 10}):
            assert (await c.get("/api/search", params=params)).json()["source"] == "database"
        assert fake.calls["search"] == 5
    # strony 1 i 2 współdzielą 12 zdjęć -> 36 unikalnych nasa_id
    assert db_count(data_dir, "images") == 36
    assert db_count(data_dir, "search_pages") == 5
    dup = db_exec(data_dir, "SELECT nasa_id, COUNT(*) FROM images GROUP BY nasa_id HAVING COUNT(*) > 1")
    assert dup == []


async def test_t03_concurrent_identical_requests_single_fetch(app_client, fake):
    setup_mars(fake)
    fake.search_delay = 0.2
    async with app_client() as c:
        results = await asyncio.gather(
            *[c.get("/api/search", params={"q": " Mars "}) for _ in range(6)]
        )
    assert all(r.status_code == 200 for r in results)
    assert fake.calls["search"] == 1
    sources = sorted(r.json()["source"] for r in results)
    assert sources == ["database"] * 5 + ["nasa"]
    orders = {tuple(i["nasa_id"] for i in r.json()["items"]) for r in results}
    assert len(orders) == 1


async def test_t03_empty_result_cached_for_15_minutes(app_client, fake, data_dir):
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "zzqq-nothing"})
        assert r.json()["source"] == "nasa" and r.json()["items"] == [] and r.json()["total_hits"] == 0
        r = await c.get("/api/search", params={"q": "zzqq-nothing"})
        assert r.json()["source"] == "database"
        assert fake.calls["search"] == 1
        exp = db_exec(data_dir, "SELECT fetched_at, expires_at FROM search_pages")[0]
        assert exp[1] is not None
        # Symulujemy upływ 16 minut.
        db_exec(data_dir, "UPDATE search_pages SET expires_at = datetime('now', '-1 minute')")
        r = await c.get("/api/search", params={"q": "zzqq-nothing"})
        assert r.json()["source"] == "nasa"
        assert fake.calls["search"] == 2
    assert db_count(data_dir, "search_pages") == 1  # stara pusta strona zastąpiona


async def test_t03_positive_results_do_not_expire(app_client, fake, data_dir):
    setup_mars(fake)
    async with app_client() as c:
        await c.get("/api/search", params={"q": "mars"})
    assert db_exec(data_dir, "SELECT expires_at FROM search_pages") == [(None,)]


@pytest.mark.parametrize(
    "params",
    [
        {"q": ""},
        {"q": "   "},
        {},
        {"q": "mars", "year_start": 2020, "year_end": 2010},
        {"q": "mars", "year_start": 1800},
        {"q": "mars", "year_end": 3000},
        {"q": "mars", "year_start": "abc"},
        {"q": "mars", "page": 0},
        {"q": "mars", "page_size": 51},
        {"q": "mars", "page_size": 0},
        {"q": "mars", "page": 500, "page_size": 24},
        {"q": "x" * 201},
    ],
)
async def test_t03_invalid_params_rejected_before_nasa(app_client, fake, params):
    async with app_client() as c:
        r = await c.get("/api/search", params=params)
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "validation_error"
    assert fake.calls["search"] == 0


async def test_t03_429_with_short_retry_after_is_retried(app_client, fake, data_dir):
    setup_mars(fake)
    fake.search_behaviour = [json_response(429, {"reason": "slow down"}, {"Retry-After": "0"})]
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mars"})
    assert r.status_code == 200 and r.json()["source"] == "nasa"
    assert fake.calls["search"] == 2


async def test_t03_429_long_retry_after_not_stored(app_client, fake, data_dir):
    fake.search_behaviour = [json_response(429, {"reason": "slow down"}, {"Retry-After": "120"})]
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mars"})
    assert r.status_code == 503
    assert r.json()["code"] == "nasa_rate_limited"
    assert r.headers["retry-after"] == "120"
    assert fake.calls["search"] == 1
    assert db_count(data_dir, "search_pages") == 0  # błąd NIE jest zapisywany jako "brak wyników"


async def test_t03_5xx_retried_then_error_not_stored(app_client, fake, data_dir):
    fake.search_behaviour = [json_response(503, "down")] * 3
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mars"})
        assert r.status_code == 502
        assert r.json()["code"] == "nasa_server_error"
        assert fake.calls["search"] == 3
        assert db_count(data_dir, "search_pages") == 0
        # Po awarii kolejne zapytanie znów próbuje NASA i zapisuje poprawny wynik.
        setup_mars(fake)
        r = await c.get("/api/search", params={"q": "mars"})
        assert r.status_code == 200 and r.json()["source"] == "nasa"


async def test_t03_timeout_is_transient(app_client, fake, data_dir):
    fake.search_behaviour = [raise_exc(httpx.ReadTimeout)] * 3
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mars"})
    assert r.status_code == 503
    assert "limit czasu" in r.json()["detail"]
    assert fake.calls["search"] == 3
    assert db_count(data_dir, "search_pages") == 0


async def test_t03_timeout_then_success(app_client, fake):
    setup_mars(fake)
    fake.search_behaviour = [raise_exc(httpx.ConnectTimeout)]
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mars"})
    assert r.status_code == 200 and fake.calls["search"] == 2


@pytest.mark.parametrize(
    "bad",
    [
        json_response(200, "<html>to nie JSON</html>"),
        json_response(200, {"collection": {"items": []}}),  # brak total_hits
        json_response(200, {"collection": {"items": "x", "metadata": {"total_hits": 1}}}),
        json_response(200, {"foo": 1}),
    ],
)
async def test_t03_corrupted_response_not_stored(app_client, fake, data_dir, bad):
    fake.search_behaviour = [bad]
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mars"})
    assert r.status_code == 502
    assert r.json()["code"] == "nasa_bad_response"
    assert fake.calls["search"] == 1  # brak ponowień dla błędów nieprzejściowych
    assert db_count(data_dir, "search_pages") == 0


async def test_t03_nasa_400_rejected(app_client, fake, data_dir):
    fake.search_behaviour = [json_response(400, {"reason": "Maximum number of search results"})]
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mars"})
    assert r.status_code == 502 and "Maximum number" in r.json()["detail"]
    assert db_count(data_dir, "search_pages") == 0


async def test_t03_invalid_items_skipped_and_duplicates_in_page(app_client, fake, data_dir):
    items = [
        nasa_item("A-1"),
        nasa_item("A-1"),  # duplikat w tej samej stronie
        {"data": [{"title": "bez nasa_id", "media_type": "image"}]},
        nasa_item("V-1", media_type="video"),
        nasa_item("../etc/passwd"),
        nasa_item("B-2"),
    ]
    fake.search_behaviour = [json_response(200, search_payload(items, 6))]
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mix"})
    assert [i["nasa_id"] for i in r.json()["items"]] == ["A-1", "B-2"]
    assert db_exec(data_dir, "SELECT item_count, skipped_count, is_complete FROM search_pages") == [(2, 4, 1)]


# ------------------------------------------------------------ jednostkowe
def test_normalization_and_keys():
    assert normalize_query("  Apollo \t\n 11  ") == "apollo 11"
    a = build_params("  MARS ", None, None, 1, 24)
    b = build_params("mars", None, None, 1, 24)
    assert a.cache_key == b.cache_key
    keys = {
        build_params("mars", None, None, 1, 24).cache_key,
        build_params("mars", None, None, 2, 24).cache_key,
        build_params("mars", None, None, 1, 25).cache_key,
        build_params("mars", 2000, None, 1, 24).cache_key,
        build_params("mars", None, 2000, 1, 24).cache_key,
        build_params("mars|page=2", None, None, 1, 24).cache_key,
        build_params("mars 2", None, None, 1, 24).cache_key,
    }
    assert len(keys) == 7


def test_variants_independent_of_order_and_host_checked():
    hosts = frozenset({"images-assets.nasa.gov"})
    for seed in range(5):
        v = extract_variants(nasa_item("X", shuffle_seed=seed)["links"], hosts)
        assert v["thumb"].endswith("X~thumb.jpg") and v["medium"].endswith("X~medium.jpg")
        assert "orig" not in v  # .tif nie jest wyświetlany w przeglądarce
    only_preview = [{"href": "https://images-assets.nasa.gov/image/Y/Y.jpg", "rel": "preview"}]
    assert extract_variants(only_preview, hosts) == {"preview_link": "https://images-assets.nasa.gov/image/Y/Y.jpg"}
    evil = [{"href": "https://evil.example.com/image/X/X~thumb.jpg", "rel": "preview"}]
    assert extract_variants(evil, hosts) == {}
    assert normalize_asset_url("http://images-assets.nasa.gov/a/b~thumb.jpg", hosts) == (
        "https://images-assets.nasa.gov/a/b~thumb.jpg"
    )
    for bad in [
        "https://images-assets.nasa.gov.evil.com/x.jpg",
        "https://user:pw@images-assets.nasa.gov/x.jpg",
        "https://images-assets.nasa.gov:8443/x.jpg",
        "file:///C:/Windows/win.ini",
        "javascript:alert(1)",
        None,
    ]:
        assert normalize_asset_url(bad, hosts) is None


def test_parse_search_optional_fields_missing():
    payload = search_payload([{"data": [{"nasa_id": "Z1", "media_type": "image"}], "links": []}], 1)
    res = parse_search(payload, frozenset({"images-assets.nasa.gov"}))
    img = res.images[0]
    assert img.title == "Z1" and img.description is None and img.keywords == [] and img.variants == {}


def test_retry_after_parsing():
    assert parse_retry_after("5") == 5.0
    assert parse_retry_after(None) is None
    assert parse_retry_after("bzdura") is None
    assert parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0.0
