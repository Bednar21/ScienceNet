"""Schematy Pydantic: walidacja wejścia i kształt odpowiedzi API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import Entry, Image

THUMB_ORDER = ("thumb", "small", "preview_link", "medium")
PREVIEW_ORDER = ("medium", "large", "small", "thumb", "preview_link")
Variant = Literal["thumb", "preview"]


def pick_variant(variants: dict[str, str], variant: str) -> str | None:
    """Wybór wariantu niezależny od kolejności linków w odpowiedzi NASA."""
    order = THUMB_ORDER if variant == "thumb" else PREVIEW_ORDER
    for name in order:
        if name in variants:
            return name
    return None


class ImageOut(BaseModel):
    id: int
    nasa_id: str
    title: str
    description: str | None = None
    date_created: str | None = None
    center: str | None = None
    keywords: list[str] = []
    photographer: str | None = None
    secondary_creator: str | None = None
    location: str | None = None
    nasa_url: str = Field(description="Strona zdjęcia w serwisie images.nasa.gov")
    thumb_url: str = Field(description="Lokalny adres miniatury (FastAPI)")
    preview_url: str = Field(description="Lokalny adres większego podglądu (FastAPI)")
    thumb_variant: str | None = Field(description="Wariant NASA użyty jako miniatura")
    preview_variant: str | None = Field(description="Wariant NASA użyty jako podgląd")

    @classmethod
    def from_model(cls, img: Image) -> ImageOut:
        variants = img.variants or {}
        return cls(
            id=img.id,
            nasa_id=img.nasa_id,
            title=img.title,
            description=img.description,
            date_created=img.date_created,
            center=img.center,
            keywords=list(img.keywords or []),
            photographer=img.photographer,
            secondary_creator=img.secondary_creator,
            location=img.location,
            nasa_url=f"https://images.nasa.gov/details/{img.nasa_id}",
            thumb_url=f"/api/images/{img.id}/content?variant=thumb",
            preview_url=f"/api/images/{img.id}/content?variant=preview",
            thumb_variant=pick_variant(variants, "thumb"),
            preview_variant=pick_variant(variants, "preview"),
        )


class SearchResponse(BaseModel):
    query: str = Field(description="Fraza po normalizacji")
    year_start: int | None
    year_end: int | None
    media_type: Literal["image"] = "image"
    items: list[ImageOut]
    total_hits: int
    page: int
    page_size: int
    total_pages: int
    source: Literal["nasa", "database"]
    cached_at: datetime = Field(description="Kiedy ta strona została pobrana z NASA")


class ImageList(BaseModel):
    items: list[ImageOut]
    total: int


TranslationLang = Literal["pl"]


class TranslationOut(BaseModel):
    image_id: int
    source_lang: str = Field(description="Język oryginału NASA")
    target_lang: TranslationLang
    text: str = Field(description="Tłumaczenie maszynowe opisu (zwykły tekst)")
    provider: str = Field(description="Serwis, który wykonał tłumaczenie")
    source: Literal["translator", "database"] = Field(
        description="translator = przetłumaczono teraz, database = z pamięci SQLite"
    )
    translated_at: datetime


# ---------------- Biblioteka ----------------

TITLE_MAX = 200
TEXT_MAX = 5000
TAG_MAX = 40
TAGS_MAX = 20


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _clean_tags(value: list[str]) -> list[str]:
    seen: list[str] = []
    for raw in value:
        tag = " ".join(str(raw).split()).lower()
        if not tag:
            continue
        if len(tag) > TAG_MAX:
            raise ValueError(f"Tag może mieć najwyżej {TAG_MAX} znaków")
        if tag not in seen:
            seen.append(tag)
    if len(seen) > TAGS_MAX:
        raise ValueError(f"Można dodać najwyżej {TAGS_MAX} tagów")
    return seen


class EntryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=TITLE_MAX)
    description: str | None = Field(default=None, max_length=TEXT_MAX)
    note: str | None = Field(default=None, max_length=TEXT_MAX)
    tags: list[str] = Field(default_factory=list, max_length=50)
    image_id: int = Field(ge=1)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Tytuł jest wymagany")
        return v

    @field_validator("description", "note")
    @classmethod
    def _text(cls, v: str | None) -> str | None:
        return _clean_text(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str]) -> list[str]:
        return _clean_tags(v)


class EntryUpdate(BaseModel):
    """PATCH: zmieniane są wyłącznie przesłane pola."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=TITLE_MAX)
    description: str | None = Field(default=None, max_length=TEXT_MAX)
    note: str | None = Field(default=None, max_length=TEXT_MAX)
    tags: list[str] | None = Field(default=None, max_length=50)
    image_id: int | None = Field(default=None, ge=1)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str | None) -> str:
        if v is None:
            raise ValueError("Tytuł nie może być pusty")
        v = " ".join(v.split())
        if not v:
            raise ValueError("Tytuł jest wymagany")
        return v

    @field_validator("image_id")
    @classmethod
    def _image(cls, v: int | None) -> int:
        if v is None:
            raise ValueError("Wpis musi mieć przypisane zdjęcie")
        return v

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str] | None) -> list[str]:
        return _clean_tags(v or [])

    @field_validator("description", "note")
    @classmethod
    def _text(cls, v: str | None) -> str | None:
        return _clean_text(v)


class EntryOut(BaseModel):
    id: int
    title: str
    description: str | None
    note: str | None
    tags: list[str]
    image: ImageOut
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, e: Entry) -> EntryOut:
        return cls(
            id=e.id,
            title=e.title,
            description=e.description,
            note=e.note,
            tags=[t.name for t in e.tags],
            image=ImageOut.from_model(e.image),
            created_at=e.created_at,
            updated_at=e.updated_at,
        )


class EntryList(BaseModel):
    items: list[EntryOut]
    total: int


class TagCount(BaseModel):
    name: str
    count: int


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "error"]
    schema_revision: str | None
    version: str
