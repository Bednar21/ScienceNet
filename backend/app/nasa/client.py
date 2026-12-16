"""Asynchroniczny klient NASA Image and Video Library (HTTPX).

* skończone limity czasu,
* ograniczone ponowienia tylko dla błędów przejściowych (transport, 429, 5xx),
* respektowanie nagłówka Retry-After (z górnym limitem),
* przekierowania obsługiwane ręcznie: każdy kolejny adres musi być HTTPS na dozwolonym hoście.
"""

from __future__ import annotations

import asyncio
import email.utils
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from ..config import Settings
from .parsing import (
    NasaResponseInvalid,
    ParsedSearch,
    normalize_asset_url,
    parse_search,
    variants_from_asset,
)

log = logging.getLogger("sciencenet.nasa")

TRANSIENT_STATUS = {429, 500, 502, 503, 504}
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
}


class NasaError(Exception):
    """Błąd komunikacji z NASA. kind: unavailable | rate_limited | server_error |
    bad_response | rejected | not_found | forbidden_host | too_large | bad_content_type."""

    def __init__(self, kind: str, message: str, *, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.retry_after = retry_after


def parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0.0, (when - datetime.now(UTC)).total_seconds())


@dataclass
class ImageStream:
    response: httpx.Response
    content_type: str
    extension: str
    content_length: int | None
    url: str


class NasaClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.allowed_hosts = settings.allowed_asset_hosts
        timeout = httpx.Timeout(
            settings.nasa_timeout_seconds, connect=settings.nasa_connect_timeout_seconds
        )
        self._http = httpx.AsyncClient(
            timeout=timeout,
            transport=transport,
            follow_redirects=False,
            headers={"User-Agent": "ScienceNet-local/1.0 (edukacyjny portal lokalny)"},
        )
        self._image_timeout = httpx.Timeout(
            settings.image_timeout_seconds, connect=settings.nasa_connect_timeout_seconds
        )
        # Liczniki tylko do diagnostyki/logów — źródło wyników NIE jest z nich wyliczane.
        self.search_requests = 0
        self.asset_requests = 0
        self.image_requests = 0

    async def aclose(self) -> None:
        await self._http.aclose()

    # ------------------------------------------------------------------ JSON
    async def _get_json(self, path: str, params: dict[str, str] | None = None) -> object:
        url = self.settings.nasa_api_base.rstrip("/") + path
        attempts = 1 + self.settings.nasa_max_retries
        last: NasaError | None = None
        for attempt in range(1, attempts + 1):
            delay = self.settings.nasa_backoff_seconds * (2 ** (attempt - 1))
            started = time.perf_counter()
            try:
                resp = await self._http.get(url, params=params)
            except httpx.TimeoutException:
                last = NasaError("unavailable", "Przekroczono limit czasu odpowiedzi NASA")
            except httpx.TransportError as exc:
                last = NasaError("unavailable", f"Brak połączenia z NASA ({type(exc).__name__})")
            else:
                ms = (time.perf_counter() - started) * 1000
                log.info("[NASA] GET %s -> HTTP %s (%.0f ms, próba %s)", resp.request.url,
                         resp.status_code, ms, attempt)
                if resp.status_code == 200:
                    try:
                        return resp.json()
                    except ValueError as exc:
                        raise NasaError("bad_response", "NASA zwróciła niepoprawny JSON") from exc
                if resp.status_code in TRANSIENT_STATUS:
                    retry_after = parse_retry_after(resp.headers.get("Retry-After"))
                    kind = "rate_limited" if resp.status_code == 429 else "server_error"
                    msg = (
                        "NASA ogranicza liczbę zapytań (HTTP 429)"
                        if kind == "rate_limited"
                        else f"Serwer NASA zwrócił błąd HTTP {resp.status_code}"
                    )
                    last = NasaError(kind, msg, retry_after=retry_after)
                    if retry_after is not None:
                        if retry_after > self.settings.nasa_retry_after_max_seconds:
                            log.warning("[NASA] Retry-After=%ss przekracza limit — bez ponowienia",
                                        retry_after)
                            raise last
                        delay = max(delay, retry_after)
                elif resp.status_code == 404:
                    raise NasaError("not_found", "NASA nie zna tego zasobu (HTTP 404)")
                else:
                    reason = ""
                    try:
                        body = resp.json()
                        if isinstance(body, dict) and isinstance(body.get("reason"), str):
                            reason = ": " + body["reason"][:300]
                    except ValueError:
                        pass
                    raise NasaError("rejected", f"NASA odrzuciła zapytanie (HTTP {resp.status_code}){reason}")
            if attempt < attempts:
                log.warning("[NASA] błąd przejściowy (%s) — ponowienie za %.1f s", last.message, delay)
                await asyncio.sleep(delay)
        assert last is not None
        raise last

    async def search(
        self,
        query: str,
        *,
        year_start: int | None,
        year_end: int | None,
        page: int,
        page_size: int,
        media_type: str = "image",
    ) -> ParsedSearch:
        params = {"q": query, "media_type": media_type, "page": str(page), "page_size": str(page_size)}
        if year_start is not None:
            params["year_start"] = str(year_start)
        if year_end is not None:
            params["year_end"] = str(year_end)
        self.search_requests += 1
        payload = await self._get_json("/search", params)
        try:
            return parse_search(payload, self.allowed_hosts)
        except NasaResponseInvalid as exc:
            raise NasaError("bad_response", f"Niepoprawna struktura odpowiedzi NASA: {exc}") from exc

    async def asset_variants(self, nasa_id: str) -> dict[str, str]:
        self.asset_requests += 1
        from urllib.parse import quote

        payload = await self._get_json(f"/asset/{quote(nasa_id, safe='')}")
        try:
            return variants_from_asset(payload, self.allowed_hosts)
        except NasaResponseInvalid as exc:
            raise NasaError("bad_response", f"Niepoprawna odpowiedź /asset: {exc}") from exc

    # ---------------------------------------------------------------- obrazy
    async def open_image(self, url: str, max_redirects: int = 3) -> ImageStream:
        """Otwiera strumień pliku graficznego. Wywołujący MUSI zamknąć response."""
        current = normalize_asset_url(url, self.allowed_hosts)
        if current is None:
            raise NasaError("forbidden_host", "Adres obrazu spoza dozwolonych hostów NASA")
        self.image_requests += 1
        for _ in range(max_redirects + 1):
            req = self._http.build_request("GET", current, timeout=self._image_timeout)
            try:
                resp = await self._http.send(req, stream=True)
            except httpx.TimeoutException as exc:
                raise NasaError("unavailable", "Przekroczono limit czasu pobierania obrazu") from exc
            except httpx.TransportError as exc:
                raise NasaError("unavailable", "Brak połączenia z serwerem obrazów NASA") from exc
            if resp.is_redirect:
                location = resp.headers.get("Location", "")
                await resp.aclose()
                nxt = normalize_asset_url(str(httpx.URL(current).join(location)), self.allowed_hosts)
                if nxt is None or not str(httpx.URL(current).join(location)).startswith("https://"):
                    raise NasaError("forbidden_host", "Przekierowanie obrazu poza dozwolone hosty NASA")
                current = nxt
                continue
            if resp.status_code != 200:
                await resp.aclose()
                if resp.status_code == 404:
                    raise NasaError("not_found", "Plik obrazu nie istnieje w NASA (HTTP 404)")
                raise NasaError("server_error", f"Serwer obrazów NASA zwrócił HTTP {resp.status_code}")
            ctype = resp.headers.get("Content-Type", "").split(";")[0].strip().lower()
            ext = ALLOWED_IMAGE_TYPES.get(ctype)
            if ext is None:
                await resp.aclose()
                raise NasaError("bad_content_type", f"Niedozwolony typ zawartości: {ctype or 'brak'}")
            length_hdr = resp.headers.get("Content-Length")
            length = int(length_hdr) if length_hdr and length_hdr.isdigit() else None
            if length is not None and length > self.settings.image_max_bytes:
                await resp.aclose()
                raise NasaError("too_large", "Plik obrazu przekracza dozwolony rozmiar")
            if resp.headers.get("Content-Encoding", "identity") not in ("identity", ""):
                length = None  # rozmiar po dekompresji jest inny niż w nagłówku
            return ImageStream(resp, ctype, ext, length, current)
        raise NasaError("forbidden_host", "Zbyt wiele przekierowań")
