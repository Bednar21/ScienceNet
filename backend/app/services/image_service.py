r"""Obrazy: lokalna pamięć plików + strumieniowanie z NASA.

Ścieżka pierwszego żądania (brak pliku na dysku):
    NASA --(porcje HTTPX)--> FastAPI StreamingResponse --> przeglądarka
                         \--> plik tymczasowy .part --(os.replace po sukcesie)--> plik docelowy
Kolejne żądania: FileResponse z dysku, bez kontaktu z NASA.

Adres pliku jest wybierany WYŁĄCZNIE na podstawie id zdjęcia w bazie i zapisanych,
zweryfikowanych wariantów NASA. Klient nie przekazuje ani URL, ani ścieżki.
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import anyio
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import async_sessionmaker

from ..config import Settings
from ..db import utcnow
from ..errors import AppError, not_found
from ..models import Image
from ..nasa.client import ALLOWED_IMAGE_TYPES, ImageStream, NasaClient, NasaError
from ..schemas import pick_variant

log = logging.getLogger("sciencenet.images")

EXT_TO_TYPE = {ext: ctype for ctype, ext in ALLOWED_IMAGE_TYPES.items()}
CACHE_HEADERS = {"Cache-Control": "public, max-age=86400"}

IMAGE_ERROR_STATUS = {
    "not_found": 404,
    "forbidden_host": 502,
    "too_large": 502,
    "bad_content_type": 502,
    "unavailable": 503,
    "rate_limited": 503,
    "server_error": 502,
    "bad_response": 502,
    "rejected": 502,
}


class TransferAborted(Exception):
    pass


class ClosingStreamingResponse(StreamingResponse):
    """StreamingResponse, który ZAWSZE kończy transfer — także gdy klient zerwie
    połączenie, wysyłka się nie powiedzie albo generator w ogóle nie wystartował.
    Dzięki temu odpowiedź źródłowa NASA jest zamykana, blokada zwalniana,
    a niekompletny plik tymczasowy usuwany od razu."""

    def __init__(self, transfer: _Transfer, **kwargs) -> None:  # noqa: ANN003
        self.transfer = transfer
        super().__init__(transfer.body(), **kwargs)

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):
                await self.body_iterator.aclose()  # type: ignore[union-attr]
                await self.transfer.cleanup()


class _Transfer:
    """Jeden transfer obrazu: NASA -> klient, z jednoczesnym zapisem do pliku .part."""

    def __init__(
        self, service: ImageService, stream: ImageStream, key: str, lock: asyncio.Lock | None,
        *, write: bool,
    ) -> None:
        self.service = service
        self.stream = stream
        self.key = key
        self.lock = lock
        self.write = write
        self.final = service.cache_dir / f"{key}{stream.extension}"
        self.tmp = service.cache_dir / f".{key}.{uuid.uuid4().hex}.part"
        self.published = False
        self.total = 0
        self.fh = None
        self._cleaned = False

    async def body(self) -> AsyncIterator[bytes]:
        limit = self.service.settings.image_max_bytes
        try:
            if self.write:
                cache_dir = self.service.cache_dir
                await anyio.to_thread.run_sync(lambda: cache_dir.mkdir(parents=True, exist_ok=True))
                self.fh = await anyio.open_file(self.tmp, "wb")
            # Bez chunk_size: porcje są przekazywane od razu, w takim rozmiarze, w jakim
            # przychodzą z sieci (aiter_bytes(N) buforowałby dane do pełnych N bajtów).
            async for chunk in self.stream.response.aiter_bytes():
                self.total += len(chunk)
                if self.total > limit:
                    raise TransferAborted("przekroczono limit rozmiaru")
                if self.fh is not None:
                    await self.fh.write(chunk)
                yield chunk
            expected = self.stream.content_length
            if expected is not None and self.total != expected:
                raise TransferAborted(f"niekompletny plik ({self.total}/{expected} B)")
            if self.fh is not None:
                await self.fh.aclose()
                self.fh = None
                await anyio.to_thread.run_sync(os.replace, self.tmp, self.final)
                self.published = True
                log.info("[OBRAZ] zapisano atomowo na dysku: %s (%d B)", self.final.name, self.total)
        except TransferAborted as exc:
            log.warning("[OBRAZ] transfer przerwany: %s — plik nie został zapisany", exc)
        except Exception as exc:
            log.warning("[OBRAZ] błąd transferu %s: %s", self.key, type(exc).__name__)
            raise
        finally:
            # Sprzątanie również przy anulowaniu (rozłączenie klienta = CancelledError).
            with anyio.CancelScope(shield=True):
                await self.cleanup()

    async def cleanup(self) -> None:
        """Idempotentne: zamyka plik i odpowiedź NASA, usuwa .part, zwalnia blokadę."""
        if self._cleaned:
            return
        self._cleaned = True
        try:
            if self.fh is not None:
                await self.fh.aclose()
                self.fh = None
            await self.stream.response.aclose()
            if self.write and not self.published:
                tmp = self.tmp
                try:
                    await anyio.to_thread.run_sync(lambda: tmp.unlink(missing_ok=True))
                except OSError:
                    log.warning("[OBRAZ] nie udało się usunąć pliku tymczasowego %s", tmp.name)
                log.info("[OBRAZ] transfer %s niezakończony (%d B) — brak pliku w pamięci podręcznej",
                         self.key, self.total)
        finally:
            if self.lock is not None:
                # Blokada zostaje w słowniku (jedna na plik), aby czekający na nią
                # nie dostali nowej blokady i nie pobrali pliku drugi raz.
                self.lock.release()


class ImageService:
    def __init__(self, sessionmaker: async_sessionmaker, nasa: NasaClient, settings: Settings):
        self.sessionmaker = sessionmaker
        self.nasa = nasa
        self.settings = settings
        self.cache_dir = settings.image_cache_dir
        self._locks: dict[str, asyncio.Lock] = {}

    # Bezpieczna nazwa: wyłącznie liczbowe id z bazy + nazwa wariantu z białej listy.
    def _base_name(self, image_id: int, variant: str) -> str:
        assert variant in ("thumb", "preview")
        return f"{int(image_id):08d}-{variant}"

    def find_cached(self, image_id: int, variant: str) -> Path | None:
        base = self._base_name(image_id, variant)
        for ext in EXT_TO_TYPE:
            path = self.cache_dir / f"{base}{ext}"
            if path.is_file():
                return path
        return None

    def _file_response(self, path: Path, image_id: int, variant: str) -> FileResponse:
        log.info("[OBRAZ] z dysku (bez NASA): id=%s wariant=%s plik=%s", image_id, variant, path.name)
        return FileResponse(
            path,
            media_type=EXT_TO_TYPE[path.suffix],
            headers={**CACHE_HEADERS, "X-ScienceNet-Image-Source": "disk"},
        )

    async def _resolve_url(self, image_id: int) -> tuple[Image, dict[str, str]]:
        async with self.sessionmaker() as session:
            img = await session.get(Image, image_id)
            if img is None:
                raise not_found(f"zdjęcie o id {image_id}")
            return img, dict(img.variants or {})

    async def _refresh_variants(self, image_id: int, nasa_id: str) -> dict[str, str]:
        """Gdy wyniki wyszukiwania nie zawierały linków — jednorazowo pytamy /asset."""
        log.info("[NASA] GET /asset/%s (brak wariantu w zapisanych metadanych)", nasa_id)
        variants = await self.nasa.asset_variants(nasa_id)
        if variants:
            async with self.sessionmaker() as session, session.begin():
                img = await session.get(Image, image_id)
                if img is not None:
                    img.variants = {**(img.variants or {}), **variants}
                    img.updated_at = utcnow()
        return variants

    async def content(self, image_id: int, variant: str) -> FileResponse | StreamingResponse:
        cached = self.find_cached(image_id, variant)
        if cached:
            return self._file_response(cached, image_id, variant)

        img, variants = await self._resolve_url(image_id)
        name = pick_variant(variants, variant)
        if name is None:
            try:
                variants = await self._refresh_variants(image_id, img.nasa_id)
            except NasaError as exc:
                raise self._error(exc) from exc
            name = pick_variant(variants, variant)
            if name is None:
                raise AppError(404, "image_variant_missing", "NASA nie udostępnia obrazu dla tego zdjęcia")
        url = variants[name]

        key = self._base_name(image_id, variant)
        lock = self._locks.setdefault(key, asyncio.Lock())
        acquired = False
        try:
            with anyio.fail_after(self.settings.image_lock_wait_seconds):
                await lock.acquire()
            acquired = True
        except TimeoutError:
            log.warning("[OBRAZ] inny zapis %s trwa zbyt długo — przesyłam bez zapisu na dysk", key)

        try:
            if acquired:
                cached = self.find_cached(image_id, variant)
                if cached:
                    lock.release()
                    acquired = False
                    return self._file_response(cached, image_id, variant)
            log.info("[OBRAZ] pobieranie pliku z NASA (strumień): id=%s wariant=%s(%s) %s",
                     image_id, variant, name, url)
            try:
                stream = await self.nasa.open_image(url)
            except NasaError as exc:
                raise self._error(exc) from exc
        except BaseException:
            if acquired:
                lock.release()
            raise

        headers = {**CACHE_HEADERS, "X-ScienceNet-Image-Source": "nasa-stream"}
        if stream.content_length is not None:
            headers["Content-Length"] = str(stream.content_length)
        transfer = self._relay(stream, key, lock if acquired else None, write=acquired)
        return ClosingStreamingResponse(transfer, media_type=stream.content_type, headers=headers)

    def _relay(
        self, stream: ImageStream, key: str, lock: asyncio.Lock | None, *, write: bool
    ) -> _Transfer:
        return _Transfer(self, stream, key, lock, write=write)

    def _error(self, exc: NasaError) -> AppError:
        return AppError(
            IMAGE_ERROR_STATUS.get(exc.kind, 502), f"image_{exc.kind}",
            f"Obraz niedostępny: {exc.message}",
        )

    def cleanup_partials(self) -> int:
        """Przy starcie usuwa porzucone pliki .part (np. po awarii zasilania)."""
        removed = 0
        if self.cache_dir.is_dir():
            for p in self.cache_dir.glob(".*.part"):
                try:
                    p.unlink()
                    removed += 1
                except OSError:
                    pass
        return removed
