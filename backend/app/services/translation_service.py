"""Tłumaczenie opisów źródłowych NASA: najpierw SQLite, dopiero potem serwis tłumaczeń.

Przetłumaczony opis jest zapisywany w tabeli translations i od tej chwili czytany
wyłącznie z bazy (także po restarcie). Równoczesne prośby o ten sam opis czekają na
jedno tłumaczenie zamiast zużywać dzienny limit kilka razy.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from ..config import Settings
from ..db import utcnow
from ..errors import AppError, not_found
from ..models import Image, Translation
from ..schemas import TranslationOut
from ..translation.client import PROVIDER, TranslationError, TranslatorClient

log = logging.getLogger("sciencenet.translation")

SOURCE_LANG = "en"  # opisy w NASA Image and Video Library są po angielsku

ERRORS = {
    "quota": (503, "translation_quota",
              "Wyczerpano dzienny limit darmowego tłumacza (MyMemory). Spróbuj ponownie jutro — "
              "oryginalny opis po angielsku jest nadal dostępny."),
    "unavailable": (503, "translation_unavailable",
                    "Serwis tłumaczeń jest teraz niedostępny. Sprawdź połączenie z internetem "
                    "i spróbuj ponownie."),
    "bad_response": (502, "translation_failed", "Nie udało się przetłumaczyć opisu"),
}


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class TranslationService:
    def __init__(self, sessionmaker: async_sessionmaker, client: TranslatorClient, settings: Settings):
        self.sessionmaker = sessionmaker
        self.client = client
        self.settings = settings
        self._locks: dict[str, asyncio.Lock] = {}

    @staticmethod
    def _out(image_id: int, row: Translation, source: str) -> TranslationOut:
        return TranslationOut(
            image_id=image_id,
            source_lang=row.source_lang,
            target_lang=row.target_lang,  # type: ignore[arg-type]
            text=row.text,
            provider=row.provider,
            source=source,  # type: ignore[arg-type]
            translated_at=row.created_at,
        )

    async def _cached(self, digest: str, target: str) -> Translation | None:
        async with self.sessionmaker() as session:
            return await session.scalar(
                select(Translation).where(
                    Translation.source_hash == digest,
                    Translation.source_lang == SOURCE_LANG,
                    Translation.target_lang == target,
                )
            )

    async def image_description(self, image_id: int, target: str) -> TranslationOut:
        async with self.sessionmaker() as session:
            img = await session.get(Image, image_id)
            if img is None:
                raise not_found(f"zdjęcie o id {image_id}")
            text = (img.description or "").strip()
        if not text:
            raise AppError(404, "no_description", "To zdjęcie nie ma opisu źródłowego")

        digest = source_hash(text)
        row = await self._cached(digest, target)
        if row is not None:
            log.info("[TŁUMACZ] opis zdjęcia %s -> %s z bazy (bez serwisu tłumaczeń)", image_id, target)
            return self._out(image_id, row, "database")

        lock = self._locks.setdefault(f"{digest}:{target}", asyncio.Lock())
        async with lock:
            row = await self._cached(digest, target)  # ktoś mógł przetłumaczyć w międzyczasie
            if row is not None:
                return self._out(image_id, row, "database")
            if not self.settings.translate_enabled:
                raise AppError(503, "translation_disabled",
                               "Tłumaczenie opisów jest wyłączone w konfiguracji (.env)")
            started = time.perf_counter()
            try:
                translated = await self.client.translate(text, SOURCE_LANG, target)
            except TranslationError as exc:
                status, code, message = ERRORS.get(exc.kind, ERRORS["bad_response"])
                log.warning("[TŁUMACZ] opis zdjęcia %s: %s", image_id, exc.message)
                raise AppError(status, code, message) from exc
            row = Translation(
                source_hash=digest,
                source_lang=SOURCE_LANG,
                target_lang=target,
                text=translated,
                provider=PROVIDER,
                created_at=utcnow(),
            )
            try:
                async with self.sessionmaker() as session, session.begin():
                    session.add(row)
            except IntegrityError:  # zapisane równolegle przez inny proces
                existing = await self._cached(digest, target)
                if existing is not None:
                    row = existing
            log.info("[TŁUMACZ] opis zdjęcia %s przetłumaczony (%s, %d znaków, %.0f ms) i zapisany w bazie",
                     image_id, PROVIDER, len(text), (time.perf_counter() - started) * 1000)
            return self._out(image_id, row, "translator")
