"""Trasy HTTP. Logika jest w services/ i repositories/, tu tylko wejście/wyjście."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .. import __version__
from ..repositories import entries as entries_repo
from ..repositories import images as images_repo
from ..schemas import (
    EntryCreate,
    EntryList,
    EntryOut,
    EntryUpdate,
    HealthOut,
    ImageList,
    ImageOut,
    SearchResponse,
    TagCount,
    TranslationLang,
    TranslationOut,
    Variant,
)
from ..services.image_service import ImageService
from ..services.search_service import SearchService, build_params
from ..services.translation_service import TranslationService

router = APIRouter()

ERR = {"description": "Błąd", "content": {"application/json": {"example": {"detail": "...", "code": "..."}}}}


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


def get_search(request: Request) -> SearchService:
    return request.app.state.search_service


def get_images(request: Request) -> ImageService:
    return request.app.state.image_service


def get_translation(request: Request) -> TranslationService:
    return request.app.state.translation_service


SessionDep = Annotated[AsyncSession, Depends(get_session)]


# ------------------------------------------------------------------- health
@router.get("/health", response_model=HealthOut, tags=["system"], summary="Stan usługi")
async def health(session: SessionDep) -> HealthOut:
    revision = None
    try:
        await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    if db_ok:
        try:  # brak tabeli alembic_version = migracje nie zostały wykonane
            revision = await session.scalar(text("SELECT version_num FROM alembic_version"))
        except Exception:
            revision = None
    ok = db_ok and revision is not None
    return HealthOut(
        status="ok" if ok else "degraded",
        database="ok" if db_ok else "error",
        schema_revision=revision,
        version=__version__,
    )


# ------------------------------------------------------------------- search
@router.get(
    "/api/search",
    response_model=SearchResponse,
    tags=["wyszukiwanie"],
    summary="Wyszukiwanie zdjęć NASA (najpierw SQLite, potem NASA)",
    responses={422: ERR, 502: ERR, 503: ERR},
)
async def search(
    response: Response,
    service: Annotated[SearchService, Depends(get_search)],
    q: Annotated[str, Query(max_length=500, description="Fraza (najlepiej po angielsku)")] = "",
    year_start: Annotated[int | None, Query(ge=1, le=9999)] = None,
    year_end: Annotated[int | None, Query(ge=1, le=9999)] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 24,
) -> SearchResponse:
    params = build_params(q, year_start, year_end, page, page_size)
    result = await service.search(params)
    # Odpowiedź wyszukiwarki nie może trafić do pamięci przeglądarki ani pośredników:
    # każde zatwierdzenie formularza ma dotrzeć do FastAPI (dowód odczytu z SQLite).
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-ScienceNet-Source"] = result.source
    return result


# ------------------------------------------------------------------- images
@router.get("/api/images", response_model=ImageList, tags=["zdjęcia"],
            summary="Zdjęcia zapisane lokalnie (do wyboru we wpisie)")
async def list_images(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ImageList:
    items, total = await images_repo.list_images(session, q=q, limit=limit, offset=offset)
    return ImageList(items=[ImageOut.from_model(i) for i in items], total=total)


@router.get("/api/images/{image_id}", response_model=ImageOut, tags=["zdjęcia"],
            summary="Metadane zdjęcia z lokalnej bazy", responses={404: ERR})
async def get_image(image_id: int, session: SessionDep) -> ImageOut:
    return ImageOut.from_model(await images_repo.get_image(session, image_id))


@router.get(
    "/api/images/{image_id}/content",
    tags=["zdjęcia"],
    summary="Bajty obrazu: z dysku (FileResponse) albo strumieniowo z NASA (StreamingResponse)",
    response_class=StreamingResponse,
    response_model=None,
    responses={200: {"content": {"image/jpeg": {}}}, 404: ERR, 502: ERR, 503: ERR},
)
async def image_content(
    image_id: int,
    service: Annotated[ImageService, Depends(get_images)],
    variant: Annotated[Variant, Query(description="thumb = miniatura, preview = większy podgląd")] = "thumb",
) -> FileResponse | StreamingResponse:
    return await service.content(image_id, variant)


@router.get(
    "/api/images/{image_id}/translation",
    response_model=TranslationOut,
    tags=["zdjęcia"],
    summary="Opis źródłowy NASA przetłumaczony maszynowo (najpierw SQLite, potem serwis tłumaczeń)",
    responses={404: ERR, 502: ERR, 503: ERR},
)
async def image_translation(
    image_id: int,
    service: Annotated[TranslationService, Depends(get_translation)],
    lang: Annotated[TranslationLang, Query(description="Język docelowy tłumaczenia")] = "pl",
) -> TranslationOut:
    return await service.image_description(image_id, lang)


# ------------------------------------------------------------------ entries
@router.get("/api/entries", response_model=EntryList, tags=["biblioteka"], summary="Lista wpisów")
async def list_entries(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    tag: Annotated[str | None, Query(max_length=40)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EntryList:
    items, total = await entries_repo.list_entries(session, q=q, tag=tag, limit=limit, offset=offset)
    return EntryList(items=[EntryOut.from_model(e) for e in items], total=total)


@router.post("/api/entries", response_model=EntryOut, status_code=status.HTTP_201_CREATED,
             tags=["biblioteka"], summary="Utwórz wpis", responses={422: ERR})
async def create_entry(payload: EntryCreate, session: SessionDep) -> EntryOut:
    async with session.begin():
        entry = await entries_repo.create_entry(session, payload.model_dump())
    await session.refresh(entry, ["tags", "image"])
    return EntryOut.from_model(entry)


@router.get("/api/entries/{entry_id}", response_model=EntryOut, tags=["biblioteka"],
            summary="Pojedynczy wpis", responses={404: ERR})
async def get_entry(entry_id: int, session: SessionDep) -> EntryOut:
    return EntryOut.from_model(await entries_repo.get_entry(session, entry_id))


@router.patch("/api/entries/{entry_id}", response_model=EntryOut, tags=["biblioteka"],
              summary="Zmień wybrane pola wpisu", responses={404: ERR, 422: ERR})
async def update_entry(entry_id: int, payload: EntryUpdate, session: SessionDep) -> EntryOut:
    changes = payload.model_dump(include=payload.model_fields_set)
    async with session.begin():
        entry = await entries_repo.update_entry(session, entry_id, changes)
    await session.refresh(entry, ["tags", "image"])
    return EntryOut.from_model(entry)


@router.delete("/api/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT,
               tags=["biblioteka"], summary="Usuń wpis (zdjęcie NASA zostaje)", responses={404: ERR})
async def delete_entry(entry_id: int, session: SessionDep) -> Response:
    async with session.begin():
        await entries_repo.delete_entry(session, entry_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/tags", response_model=list[TagCount], tags=["biblioteka"],
            summary="Tagi używane we wpisach")
async def list_tags(session: SessionDep) -> list[TagCount]:
    return [TagCount(name=n, count=c) for n, c in await entries_repo.tag_counts(session)]

