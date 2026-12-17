"""Tłumaczenie opisów źródłowych NASA: SQLite przed serwisem, podział na fragmenty, błędy."""

from __future__ import annotations

import asyncio

import httpx

from app.translation.client import MAX_CHUNK_BYTES, split_text
from tests.conftest import db_count, db_exec
from tests.fakes import mymemory_payload, nasa_item


def _seed(fake, description: str | None = "Mars rover image. It shows layered rocks.", n: int = 1,
          page_size: int = 24, prefix: str = "TR"):
    items = [nasa_item(f"{prefix}-{i:02d}", f"Zdjęcie {i}", description=description) for i in range(n)]
    fake.pages[("mars", 1, page_size)] = (items, n)


async def _image_id(c: httpx.AsyncClient) -> int:
    r = await c.get("/api/search", params={"q": "mars"})
    assert r.status_code == 200, r.text
    return r.json()["items"][0]["id"]


async def test_first_translation_from_service_then_from_database(app_client, fake, translator, data_dir):
    _seed(fake)
    async with app_client() as c:
        image_id = await _image_id(c)
        r = await c.get(f"/api/images/{image_id}/translation", params={"lang": "pl"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["text"] == "PL: Mars rover image. It shows layered rocks."
        assert body["source"] == "translator"
        assert (body["source_lang"], body["target_lang"], body["provider"]) == ("en", "pl", "MyMemory")
        assert translator.calls["translate"] == 1
        assert translator.queries == ["Mars rover image. It shows layered rocks."]

        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.json()["source"] == "database"
        assert translator.calls["translate"] == 1, "drugie żądanie nie może pytać serwisu"
    assert db_count(data_dir, "translations") == 1

    # Restart backendu: tłumaczenie nadal z bazy.
    async with app_client() as c:
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 200
        assert r.json()["source"] == "database"
    assert translator.calls["translate"] == 1


async def test_only_description_text_is_sent_and_email_only_when_configured(app_client, fake, translator):
    _seed(fake)
    async with app_client() as c:
        image_id = await _image_id(c)
        await c.get(f"/api/images/{image_id}/translation")
    assert translator.calls["other"] == 0
    assert translator.queries == ["Mars rover image. It shows layered rocks."]
    assert all("de" not in r.url.params for r in translator.requests)

    _seed(fake, "Another description.", page_size=1, prefix="TE")
    seen: list[httpx.Request] = []

    def capture(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=mymemory_payload("Inny opis."))

    translator.behaviour.append(capture)
    async with app_client(translate_email="ja@example.org") as c:
        r = await c.get("/api/search", params={"q": "mars", "page_size": 1})
        image_id = r.json()["items"][0]["id"]
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 200, r.text
    assert seen and seen[0].url.params.get("de") == "ja@example.org"
    assert seen[0].url.params.get("langpair") == "en|pl"


async def test_identical_descriptions_share_one_translation(app_client, fake, translator, data_dir):
    _seed(fake, "Same text for both.", n=2)
    async with app_client() as c:
        r = await c.get("/api/search", params={"q": "mars"})
        ids = [i["id"] for i in r.json()["items"]]
        assert len(ids) == 2
        first = await c.get(f"/api/images/{ids[0]}/translation")
        second = await c.get(f"/api/images/{ids[1]}/translation")
        assert first.json()["text"] == second.json()["text"]
        assert second.json()["source"] == "database"
    assert translator.calls["translate"] == 1
    assert db_count(data_dir, "translations") == 1


async def test_concurrent_requests_translate_once(app_client, fake, translator):
    _seed(fake)
    translator.delay = 0.2
    async with app_client() as c:
        image_id = await _image_id(c)
        results = await asyncio.gather(*(c.get(f"/api/images/{image_id}/translation") for _ in range(4)))
        assert [r.status_code for r in results] == [200] * 4
        assert sorted(r.json()["source"] for r in results) == ["database"] * 3 + ["translator"]
    assert translator.calls["translate"] == 1


async def test_changed_description_gets_new_translation(app_client, fake, translator, data_dir):
    _seed(fake)
    async with app_client() as c:
        image_id = await _image_id(c)
        await c.get(f"/api/images/{image_id}/translation")
        db_exec(data_dir, "UPDATE images SET description = ? WHERE id = ?", ("Updated text.", image_id))
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.json()["text"] == "PL: Updated text."
        assert r.json()["source"] == "translator"
    assert translator.calls["translate"] == 2


async def test_long_description_split_into_chunks_and_rejoined(app_client, fake, translator):
    para1 = " ".join(f"Sentence {i}: the rover drove across the crater floor and photographed rocks." for i in range(18))
    assert len(para1.encode()) > 2 * MAX_CHUNK_BYTES  # co najmniej 3 fragmenty
    description = f"{para1}\n\nPhoto credit: NASA/JPL-Caltech"
    _seed(fake, description)
    async with app_client() as c:
        image_id = await _image_id(c)
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 200, r.text
        text = r.json()["text"]
    assert len(translator.queries) >= 4
    assert all(len(q.encode("utf-8")) <= MAX_CHUNK_BYTES for q in translator.queries)
    lines = text.split("\n")
    assert len(lines) == 3 and lines[1] == "" and lines[2] == "PL: Photo credit: NASA/JPL-Caltech"
    assert lines[0].startswith("PL: Sentence 0:") and lines[0].count("PL: ") >= 3
    assert "Sentence 17:" in lines[0]


def test_split_text_limits_and_utf8():
    assert split_text("  One. Two!  \r\n\r\n\nThree?  ") == [["One. Two!"], [], [], ["Three?"]]
    word = "ż" * 400  # 800 bajtów bez spacji
    chunks = split_text(f"Start. {word} end.", limit=100)[0]
    assert all(len(c.encode("utf-8")) <= 100 for c in chunks)
    assert "".join(chunks).replace(" ", "") == f"Start.{word}end."
    assert split_text("\n\n") == []


async def test_quota_exhausted_is_an_error_and_not_saved(app_client, fake, translator, data_dir):
    _seed(fake)
    warning = "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS FOR TODAY."
    translator.behaviour.append(lambda _: httpx.Response(200, json=mymemory_payload(warning, 429, quota_finished=True)))
    async with app_client() as c:
        image_id = await _image_id(c)
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 503
        assert r.json()["code"] == "translation_quota"
        assert "limit" in r.json()["detail"]
    assert db_count(data_dir, "translations") == 0

    # Ostrzeżenie o limicie podane jako „tłumaczenie” z kodem 200 też nie jest zapisywane.
    translator.behaviour.append(lambda _: httpx.Response(200, json=mymemory_payload(warning)))
    async with app_client() as c:
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.json()["code"] == "translation_quota"
    assert db_count(data_dir, "translations") == 0


async def test_transient_errors_are_retried_then_succeed(app_client, fake, translator):
    _seed(fake)
    translator.behaviour.extend([lambda _: httpx.Response(503, text="chwilowo"),
                                 lambda _: httpx.Response(502, text="chwilowo")])
    async with app_client() as c:
        image_id = await _image_id(c)
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 200, r.text
    assert translator.calls["translate"] == 3


async def test_offline_and_bad_responses(app_client, fake, translator, data_dir):
    _seed(fake)
    async with app_client(translate_max_retries=1) as c:
        image_id = await _image_id(c)
        translator.offline = True
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 503 and r.json()["code"] == "translation_unavailable"
        assert translator.calls["translate"] == 2  # jedna próba + jedno ponowienie
        translator.offline = False

        translator.behaviour.append(lambda _: httpx.Response(200, text="<html>nie JSON</html>"))
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 502 and r.json()["code"] == "translation_failed"

        translator.behaviour.append(lambda _: httpx.Response(200, json=mymemory_payload("", 200)))
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 502

        translator.behaviour.append(lambda _: httpx.Response(200, json=mymemory_payload("INVALID LANGUAGE PAIR", 403)))
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 502
    assert db_count(data_dir, "translations") == 0


async def test_html_entities_are_unescaped_and_text_is_plain(app_client, fake, translator):
    _seed(fake, "It's <b>bold</b>.")
    translator.behaviour.append(lambda _: httpx.Response(200, json=mymemory_payload("To jest &#39;<b>pogrubione</b>&#39;.")))
    async with app_client() as c:
        image_id = await _image_id(c)
        r = await c.get(f"/api/images/{image_id}/translation")
    # Tekst zwracany jako zwykły tekst w JSON — frontend renderuje go jako tekst, nie HTML.
    assert r.json()["text"] == "To jest '<b>pogrubione</b>'."


async def test_missing_image_description_lang_and_disabled(app_client, fake, translator):
    _seed(fake, description=None)
    async with app_client() as c:
        image_id = await _image_id(c)
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 404 and r.json()["code"] == "no_description"
        r = await c.get("/api/images/999999/translation")
        assert r.status_code == 404 and r.json()["code"] == "not_found"
        r = await c.get(f"/api/images/{image_id}/translation", params={"lang": "de"})
        assert r.status_code == 422
    _seed(fake, page_size=1, prefix="TD")
    async with app_client(translate_enabled=False) as c:
        r = await c.get("/api/search", params={"q": "mars", "page_size": 1})
        image_id = r.json()["items"][0]["id"]
        r = await c.get(f"/api/images/{image_id}/translation")
        assert r.status_code == 503 and r.json()["code"] == "translation_disabled"
    assert translator.calls["translate"] == 0
