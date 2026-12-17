"""Model danych (SQLAlchemy 2).

Dane NASA (images, search_pages, search_page_items) są oddzielone od danych
użytkownika (entries, tags, entry_tags). Usunięcie wpisu nie usuwa zdjęcia ani
zapamiętanych wyników wyszukiwania.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, UTCDateTime, utcnow


class Image(Base):
    """Metadane jednego zdjęcia NASA; nasa_id jest unikalne (deduplikacja)."""

    __tablename__ = "images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nasa_id: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(1000), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    date_created: Mapped[str | None] = mapped_column(String(64))
    center: Mapped[str | None] = mapped_column(String(100))
    keywords: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    photographer: Mapped[str | None] = mapped_column(String(500))
    secondary_creator: Mapped[str | None] = mapped_column(String(500))
    location: Mapped[str | None] = mapped_column(String(500))
    # nazwa wariantu (thumb/small/medium/large/orig/preview_link) -> zweryfikowany adres HTTPS NASA
    variants: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    first_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class Translation(Base):
    """Tłumaczenie maszynowe tekstu źródłowego NASA (np. opisu zdjęcia).

    Kluczem jest skrót SHA-256 oryginału i para języków: zmiana opisu w NASA oznacza
    nowe tłumaczenie, a identyczne opisy różnych zdjęć dzielą jedno."""

    __tablename__ = "translations"
    __table_args__ = (UniqueConstraint("source_hash", "source_lang", "target_lang"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_lang: Mapped[str] = mapped_column(String(8), nullable=False)
    target_lang: Mapped[str] = mapped_column(String(8), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class SearchPage(Base):
    """Jedna zapamiętana strona wyników NASA dla jednoznacznego klucza zapytania."""

    __tablename__ = "search_pages"
    __table_args__ = (
        CheckConstraint("page >= 1", name="page_positive"),
        CheckConstraint("page_size >= 1 AND page_size <= 50", name="page_size_range"),
        CheckConstraint("total_hits >= 0", name="total_hits_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cache_key: Mapped[str] = mapped_column(String(600), unique=True, nullable=False)
    query: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    media_type: Mapped[str] = mapped_column(String(20), nullable=False)
    year_start: Mapped[int | None] = mapped_column(Integer)
    year_end: Mapped[int | None] = mapped_column(Integer)
    page: Mapped[int] = mapped_column(Integer, nullable=False)
    page_size: Mapped[int] = mapped_column(Integer, nullable=False)
    total_hits: Mapped[int] = mapped_column(Integer, nullable=False)
    item_count: Mapped[int] = mapped_column(Integer, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fetched_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    # NULL = wynik nie wygasa (wyniki dodatnie); wartość = wygaśnięcie pustego wyniku
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    items: Mapped[list[SearchPageItem]] = relationship(
        back_populates="search_page",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="SearchPageItem.position",
    )


class SearchPageItem(Base):
    """Powiązanie: które zdjęcie stoi na której pozycji danej strony wyników."""

    __tablename__ = "search_page_items"
    __table_args__ = (
        UniqueConstraint("search_page_id", "image_id", name="uq_search_page_items_page_image"),
        CheckConstraint("position >= 0", name="position_nonneg"),
    )

    search_page_id: Mapped[int] = mapped_column(
        ForeignKey("search_pages.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    image_id: Mapped[int] = mapped_column(
        ForeignKey("images.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    search_page: Mapped[SearchPage] = relationship(back_populates="items")
    image: Mapped[Image] = relationship()


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)


class EntryTag(Base):
    __tablename__ = "entry_tags"

    entry_id: Mapped[int] = mapped_column(
        ForeignKey("entries.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[int] = mapped_column(
        ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class Entry(Base):
    """Własny wpis naukowy użytkownika, odwołujący się do zdjęcia NASA."""

    __tablename__ = "entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    image_id: Mapped[int] = mapped_column(
        ForeignKey("images.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    image: Mapped[Image] = relationship(lazy="joined")
    tags: Mapped[list[Tag]] = relationship(
        secondary="entry_tags", lazy="selectin", order_by="Tag.name"
    )
