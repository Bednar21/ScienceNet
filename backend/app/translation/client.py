"""Klient tłumaczeń maszynowych MyMemory (https://mymemory.translated.net, HTTPX).

* darmowe API bez klucza i bez rejestracji; dzienny limit znaków (anonimowo ok. 5 000),
* do serwisu trafia WYŁĄCZNIE publiczny tekst opisu NASA — nic o użytkowniku,
* pojedyncze zapytanie ma limit 500 bajtów, więc dłuższy opis jest dzielony na akapity,
  zdania i (w ostateczności) słowa, a po tłumaczeniu składany z powrotem,
* skończone limity czasu, ograniczone ponowienia tylko dla błędów przejściowych,
* wyczerpany limit dzienny jest rozpoznawany i NIE jest traktowany jak tłumaczenie.
"""

from __future__ import annotations

import asyncio
import html
import logging
import re
import time

import httpx

from ..config import Settings

log = logging.getLogger("sciencenet.translation")

PROVIDER = "MyMemory"
MAX_CHUNK_BYTES = 450  # zapas względem limitu 500 bajtów na zapytanie
CONCURRENCY = 3
TRANSIENT_STATUS = {500, 502, 503, 504}
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
_QUOTA_MARKERS = ("MYMEMORY WARNING", "YOU USED ALL AVAILABLE FREE TRANSLATIONS")


class TranslationError(Exception):
    """Błąd tłumaczenia. kind: unavailable | quota | bad_response."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


def _nbytes(text: str) -> int:
    return len(text.encode("utf-8"))


def _cut(word: str, limit: int) -> list[str]:
    """Słowo dłuższe niż limit (np. adres) — cięcie po znakach, nigdy w środku znaku UTF-8."""
    parts: list[str] = []
    current = ""
    for ch in word:
        if current and _nbytes(current + ch) > limit:
            parts.append(current)
            current = ""
        current += ch
    if current:
        parts.append(current)
    return parts


def _pack(pieces: list[str], limit: int) -> list[str]:
    """Łączy kolejne kawałki spacją, dopóki fragment mieści się w limicie bajtów."""
    chunks: list[str] = []
    current = ""
    for piece in pieces:
        candidate = f"{current} {piece}" if current else piece
        if _nbytes(candidate) <= limit:
            current = candidate
            continue
        if current:
            chunks.append(current)
        current = piece
    if current:
        chunks.append(current)
    return chunks


def split_text(text: str, limit: int = MAX_CHUNK_BYTES) -> list[list[str]]:
    """Tekst -> akapity (linie) -> fragmenty o długości najwyżej `limit` bajtów.

    Pusta linia daje pustą listę (zachowanie odstępów między akapitami)."""
    paragraphs: list[list[str]] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = " ".join(line.split())
        if not line:
            paragraphs.append([])
            continue
        pieces: list[str] = []
        for sentence in _SENTENCE_END.split(line):
            if _nbytes(sentence) <= limit:
                pieces.append(sentence)
                continue
            for word in sentence.split(" "):
                pieces.extend(_cut(word, limit) if _nbytes(word) > limit else [word])
        paragraphs.append(_pack(pieces, limit))
    # Bez pustych linii na początku i końcu.
    while paragraphs and not paragraphs[0]:
        paragraphs.pop(0)
    while paragraphs and not paragraphs[-1]:
        paragraphs.pop()
    return paragraphs


class TranslatorClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        timeout = httpx.Timeout(settings.translate_timeout_seconds, connect=5.0)
        self._http = httpx.AsyncClient(
            timeout=timeout,
            transport=transport,
            follow_redirects=False,
            headers={"User-Agent": "ScienceNet-local/1.0 (edukacyjny portal lokalny)"},
        )
        self.requests = 0  # tylko do diagnostyki/logów

    async def aclose(self) -> None:
        await self._http.aclose()

    async def translate(self, text: str, source: str, target: str) -> str:
        paragraphs = split_text(text)
        unique = list(dict.fromkeys(c for p in paragraphs for c in p))
        if not unique:
            raise TranslationError("bad_response", "Brak tekstu do przetłumaczenia")
        done: dict[str, str] = {}
        # Partie po CONCURRENCY fragmentów; pierwszy błąd przerywa całe tłumaczenie
        # (niepełne tłumaczenie nie jest pokazywane ani zapisywane).
        for start in range(0, len(unique), CONCURRENCY):
            batch = unique[start : start + CONCURRENCY]
            results = await asyncio.gather(
                *(self._chunk(c, source, target) for c in batch), return_exceptions=True
            )
            for chunk, result in zip(batch, results, strict=True):
                if isinstance(result, BaseException):
                    raise result
                done[chunk] = result
        return "\n".join(" ".join(done[c] for c in p) for p in paragraphs)

    async def _chunk(self, chunk: str, source: str, target: str) -> str:
        url = self.settings.translate_api_base.rstrip("/") + "/get"
        params = {"q": chunk, "langpair": f"{source}|{target}"}
        if self.settings.translate_email:
            params["de"] = self.settings.translate_email
        attempts = 1 + self.settings.translate_max_retries
        last: TranslationError | None = None
        for attempt in range(1, attempts + 1):
            self.requests += 1
            started = time.perf_counter()
            try:
                resp = await self._http.get(url, params=params)
            except httpx.TimeoutException:
                last = TranslationError("unavailable", "Przekroczono limit czasu odpowiedzi tłumacza")
            except httpx.TransportError as exc:
                last = TranslationError(
                    "unavailable", f"Brak połączenia z serwisem tłumaczeń ({type(exc).__name__})"
                )
            else:
                ms = (time.perf_counter() - started) * 1000
                log.info("[TŁUMACZ] GET %s %s -> HTTP %s (%d B, %.0f ms, próba %s)", PROVIDER,
                         params["langpair"], resp.status_code, _nbytes(chunk), ms, attempt)
                if resp.status_code == 200:
                    return self._parse(resp)
                if resp.status_code == 429:
                    raise TranslationError("quota", "Wyczerpano dzienny limit darmowego tłumacza")
                if resp.status_code not in TRANSIENT_STATUS:
                    raise TranslationError(
                        "bad_response", f"Serwis tłumaczeń odrzucił zapytanie (HTTP {resp.status_code})"
                    )
                last = TranslationError(
                    "unavailable", f"Serwis tłumaczeń zwrócił błąd HTTP {resp.status_code}"
                )
            if attempt < attempts:
                await asyncio.sleep(self.settings.translate_backoff_seconds * (2 ** (attempt - 1)))
        assert last is not None
        raise last

    @staticmethod
    def _parse(resp: httpx.Response) -> str:
        try:
            body = resp.json()
        except ValueError as exc:
            raise TranslationError("bad_response", "Serwis tłumaczeń zwrócił niepoprawny JSON") from exc
        if not isinstance(body, dict):
            raise TranslationError("bad_response", "Niepoprawna odpowiedź serwisu tłumaczeń")
        data = body.get("responseData")
        text = data.get("translatedText") if isinstance(data, dict) else None
        status = str(body.get("responseStatus", ""))
        if body.get("quotaFinished") is True or status == "429" or (
            isinstance(text, str) and any(m in text.upper() for m in _QUOTA_MARKERS)
        ):
            raise TranslationError("quota", "Wyczerpano dzienny limit darmowego tłumacza")
        if status != "200":
            details = body.get("responseDetails")
            reason = f": {details[:200]}" if isinstance(details, str) and details else ""
            raise TranslationError("bad_response", f"Serwis tłumaczeń odrzucił tekst{reason}")
        if not isinstance(text, str) or not text.strip():
            raise TranslationError("bad_response", "Serwis tłumaczeń zwrócił pusty tekst")
        return html.unescape(text).strip()
