"""Wyszukiwanie: jeden algorytm dla wszystkich zapytań.

1. Walidacja i normalizacja parametrów (przed jakimkolwiek kontaktem z NASA).
2. Odczyt kompletnej, niewygasłej strony z SQLite po kluczu  -> source=database.
3. Brak strony: blokada per klucz, ponowne sprawdzenie bazy, pobranie TYLKO tej strony
   z NASA (bez otwartej transakcji), atomowy zapis strony, zdjęć i powiązań -> source=nasa.

Pusta baza to po prostu przypadek "brak strony" — nie istnieje flaga "pierwsze uruchomienie".
"""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import quote

from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..config import Settings
from ..db import utcnow
from ..errors import AppError, invalid
from ..models import Image, SearchPage, SearchPageItem
from ..nasa.client import NasaClient, NasaError
from ..nasa.parsing import ParsedSearch
from ..schemas import ImageOut, SearchResponse

log = logging.getLogger("sciencenet.search")

MEDIA_TYPE = "image"
QUERY_MAX = 200
MIN_YEAR = 1900
NASA_MAX_RESULTS = 10_000  # NASA zwraca HTTP 400 dla page*page_size > 10000


@dataclass(frozen=True)
class SearchParams:
    query: str
    year_start: int | None
    year_end: int | None
    page: int
    page_size: int
    media_type: str = MEDIA_TYPE

    @property
    def cache_key(self) -> str:
        # Każdy składnik jest jawnie nazwany i zakodowany, więc klucz jest jednoznaczny.
        return (
            f"v1|q={quote(self.query, safe='')}|media={self.media_type}"
            f"|ys={self.year_start if self.year_start is not None else ''}"
            f"|ye={self.year_end if self.year_end is not None else ''}"
            f"|page={self.page}|size={self.page_size}"
        )


def normalize_query(raw: str | None) -> str:
    """Usuwa skrajne spacje, scala białe znaki, ujednolica wielkość liter."""
    return " ".join((raw or "").split()).lower()


def build_params(
    q: str | None, year_start: int | None, year_end: int | None, page: int, page_size: int
) -> SearchParams:
    query = normalize_query(q)
    if not query:
        raise invalid("Wpisz frazę wyszukiwania", "q")
    if len(query) > QUERY_MAX:
        raise invalid(f"Fraza może mieć najwyżej {QUERY_MAX} znaków", "q")
    max_year = utcnow().year + 1
    for name, year in (("year_start", year_start), ("year_end", year_end)):
        if year is not None and not (MIN_YEAR <= year <= max_year):
            raise invalid(f"Rok musi być z zakresu {MIN_YEAR}–{max_year}", name)
    if year_start is not None and year_end is not None and year_start > year_end:
        raise invalid("Rok początkowy nie może być późniejszy niż końcowy", "year_start")
    if page < 1:
        raise invalid("Numer strony zaczyna się od 1", "page")
    if not 1 <= page_size <= 50:
        raise invalid("Rozmiar strony musi być z zakresu 1–50", "page_size")
    if page * page_size > NASA_MAX_RESULTS:
        raise invalid(
            f"NASA udostępnia najwyżej {NASA_MAX_RESULTS} pierwszych wyników — zawęź frazę", "page"
        )
    return SearchParams(query, year_start, year_end, page, page_size)


class _KeyLocks:
    """Blokady asyncio per klucz z licznikiem użyć (słownik nie rośnie bez końca)."""

    def __init__(self) -> None:
        self._locks: dict[str, tuple[asyncio.Lock, int]] = {}

    @asynccontextmanager
    async def hold(self, key: str) -> AsyncIterator[None]:
        lock, users = self._locks.get(key, (asyncio.Lock(), 0))
        self._locks[key] = (lock, users + 1)
        try:
            async with lock:
                yield
        finally:
            lock, users = self._locks[key]
            if users <= 1:
                del self._locks[key]
            else:
                self._locks[key] = (lock, users - 1)

    def __len__(self) -> int:
        return len(self._locks)


NASA_ERROR_STATUS = {
    "unavailable": 503,
    "rate_limited": 503,
    "server_error": 502,
    "bad_response": 502,
    "rejected": 502,
    "not_found": 502,
}


def nasa_error_to_app(exc: NasaError) -> AppError:
    headers = None
    if exc.retry_after is not None:
        headers = {"Retry-After": str(int(math.ceil(exc.retry_after)))}
    return AppError(
        NASA_ERROR_STATUS.get(exc.kind, 502),
        f"nasa_{exc.kind}",
        "Nie udało się pobrać wyników z NASA: "
        f"{exc.message}. Zapisane wcześniej wyniki nadal działają — spróbuj ponownie za chwilę.",
        headers=headers,
    )


class SearchService:
    def __init__(self, sessionmaker: async_sessionmaker, nasa: NasaClient, settings: Settings):
        self.sessionmaker = sessionmaker
        self.nasa = nasa
        self.settings = settings
        self.locks = _KeyLocks()

    async def search(self, params: SearchParams) -> SearchResponse:
        key = params.cache_key
        cached = await self._load(key)
        if cached is not None:
            return cached
        async with self.locks.hold(key):
            # Ponowne sprawdzenie po uzyskaniu blokady: równoległe identyczne zapytanie
            # mogło właśnie zapisać tę stronę — wtedy nie pytamy NASA drugi raz.
            cached = await self._load(key, after_lock=True)
            if cached is not None:
                return cached
            log.info("[NASA] brak strony w bazie -> wyjście do NASA /search key=%s", key)
            try:
                result = await self.nasa.search(
                    params.query,
                    year_start=params.year_start,
                    year_end=params.year_end,
                    page=params.page,
                    page_size=params.page_size,
                    media_type=params.media_type,
                )
            except NasaError as exc:
                log.warning("[NASA] niepowodzenie (%s): %s — nic nie zapisano", exc.kind, exc.message)
                raise nasa_error_to_app(exc) from exc
            await self._store(params, result)
            stored = await self._load(key, source="nasa")
            assert stored is not None
            return stored

    # ------------------------------------------------------------ odczyt
    async def _load(
        self, key: str, *, after_lock: bool = False, source: str = "database"
    ) -> SearchResponse | None:
        async with self.sessionmaker() as session:
            page = await session.scalar(
                select(SearchPage).where(SearchPage.cache_key == key, SearchPage.is_complete)
            )
            if page is None:
                if source == "database":
                    log.info("[DB] odczyt%s: brak kompletnej strony key=%s",
                             " po blokadzie" if after_lock else "", key)
                return None
            if page.expires_at is not None and page.expires_at <= utcnow():
                log.info("[DB] odczyt: pusty wynik wygasł (%s) key=%s", page.expires_at, key)
                return None
            rows = await session.scalars(
                select(Image)
                .join(SearchPageItem, SearchPageItem.image_id == Image.id)
                .where(SearchPageItem.search_page_id == page.id)
                .order_by(SearchPageItem.position)
            )
            images = list(rows)
            if source == "database":
                log.info("[DB] odczyt strony z SQLite%s: %d pozycji, pobrana %s key=%s",
                         " (po blokadzie)" if after_lock else "", len(images),
                         page.fetched_at.isoformat(), key)
            return SearchResponse(
                query=page.query,
                year_start=page.year_start,
                year_end=page.year_end,
                items=[ImageOut.from_model(i) for i in images],
                total_hits=page.total_hits,
                page=page.page,
                page_size=page.page_size,
                total_pages=_total_pages(page.total_hits, page.page_size),
                source=source,  # type: ignore[arg-type]
                cached_at=page.fetched_at,
            )

    # ------------------------------------------------------------- zapis
    async def _store(self, params: SearchParams, result: ParsedSearch) -> None:
        now = utcnow()
        expires: datetime | None = None
        if not result.images:
            expires = now + timedelta(minutes=self.settings.empty_result_ttl_minutes)
        async with self.sessionmaker() as session, session.begin():
            await self._store_in(session, params, result, now, expires)
        log.info("[DB] zapisano atomowo stronę: %d zdjęć (pominięto %d), total_hits=%d%s",
                 len(result.images), result.skipped, result.total_hits,
                 f", pusty wynik ważny do {expires.isoformat()}" if expires else "")

    async def _store_in(
        self,
        session: AsyncSession,
        params: SearchParams,
        result: ParsedSearch,
        now: datetime,
        expires: datetime | None,
    ) -> None:
        # Stara (np. wygasła pusta) strona o tym kluczu jest zastępowana w tej samej transakcji.
        await session.execute(delete(SearchPage).where(SearchPage.cache_key == params.cache_key))
        page = SearchPage(
            cache_key=params.cache_key,
            query=params.query,
            media_type=params.media_type,
            year_start=params.year_start,
            year_end=params.year_end,
            page=params.page,
            page_size=params.page_size,
            total_hits=result.total_hits,
            item_count=len(result.images),
            skipped_count=result.skipped,
            is_complete=False,
            fetched_at=now,
            expires_at=expires,
        )
        session.add(page)
        await session.flush()
        for position, img in enumerate(result.images):
            values = {
                "nasa_id": img.nasa_id,
                "title": img.title,
                "description": img.description,
                "date_created": img.date_created,
                "center": img.center,
                "keywords": img.keywords,
                "photographer": img.photographer,
                "secondary_creator": img.secondary_creator,
                "location": img.location,
                "variants": img.variants,
            }
            stmt = sqlite_insert(Image).values(**values, first_seen_at=now, updated_at=now)
            stmt = stmt.on_conflict_do_update(
                index_elements=[Image.nasa_id], set_={**values, "updated_at": now}
            ).returning(Image.id)
            image_id = (await session.execute(stmt)).scalar_one()
            session.add(SearchPageItem(search_page_id=page.id, position=position, image_id=image_id))
        await session.flush()
        # Strona staje się "kompletna" dopiero, gdy wszystkie powiązania są zapisane;
        # całość jest zatwierdzana jedną transakcją (albo wszystko, albo nic).
        page.is_complete = True


def _total_pages(total_hits: int, page_size: int) -> int:
    reachable = min(total_hits, NASA_MAX_RESULTS)
    return max(1, math.ceil(reachable / page_size)) if reachable else 0
