"""Dostęp do bazy dla biblioteki użytkownika (wpisy + tagi)."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import utcnow
from ..errors import AppError, not_found
from ..models import Entry, EntryTag, Image, Tag


def _like(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


async def _require_image(session: AsyncSession, image_id: int) -> Image:
    img = await session.get(Image, image_id)
    if img is None:
        raise AppError(
            422,
            "validation_error",
            "Wybrane zdjęcie nie istnieje w lokalnej bazie",
            errors=[{"field": "image_id", "message": "Zdjęcie o tym id nie istnieje"}],
        )
    return img


async def _tags_for(session: AsyncSession, names: list[str]) -> list[Tag]:
    if not names:
        return []
    existing = {t.name: t for t in await session.scalars(select(Tag).where(Tag.name.in_(names)))}
    result = []
    for name in names:
        tag = existing.get(name)
        if tag is None:
            tag = Tag(name=name)
            session.add(tag)
        result.append(tag)
    return result


async def get_entry(session: AsyncSession, entry_id: int) -> Entry:
    entry = await session.get(Entry, entry_id)
    if entry is None:
        raise not_found(f"wpis o id {entry_id}")
    return entry


async def list_entries(
    session: AsyncSession, *, q: str | None, tag: str | None, limit: int, offset: int
) -> tuple[list[Entry], int]:
    stmt = select(Entry)
    if q:
        pattern = _like(" ".join(q.split()))
        stmt = stmt.where(
            or_(
                Entry.title.ilike(pattern, escape="\\"),
                Entry.description.ilike(pattern, escape="\\"),
                Entry.note.ilike(pattern, escape="\\"),
            )
        )
    if tag:
        tag_name = " ".join(tag.split()).lower()
        stmt = stmt.where(
            Entry.id.in_(
                select(EntryTag.entry_id).join(Tag, Tag.id == EntryTag.tag_id).where(Tag.name == tag_name)
            )
        )
    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = await session.scalars(
        stmt.order_by(Entry.updated_at.desc(), Entry.id.desc()).limit(limit).offset(offset)
    )
    return list(rows.unique()), int(total or 0)


async def create_entry(session: AsyncSession, data: dict) -> Entry:
    image = await _require_image(session, data["image_id"])
    now = utcnow()
    entry = Entry(
        title=data["title"],
        description=data.get("description"),
        note=data.get("note"),
        image=image,
        created_at=now,
        updated_at=now,
    )
    entry.tags = await _tags_for(session, data.get("tags") or [])
    session.add(entry)
    await session.flush()
    return entry


async def update_entry(session: AsyncSession, entry_id: int, changes: dict) -> Entry:
    entry = await get_entry(session, entry_id)
    if "image_id" in changes:
        entry.image = await _require_image(session, changes["image_id"])
    for field in ("title", "description", "note"):
        if field in changes:
            setattr(entry, field, changes[field])
    if "tags" in changes:
        entry.tags = await _tags_for(session, changes["tags"])
    entry.updated_at = utcnow()
    await session.flush()
    await _drop_unused_tags(session)
    return entry


async def delete_entry(session: AsyncSession, entry_id: int) -> None:
    entry = await get_entry(session, entry_id)
    await session.delete(entry)  # entry_tags usuwa ON DELETE CASCADE; zdjęcie zostaje
    await session.flush()
    await _drop_unused_tags(session)


async def _drop_unused_tags(session: AsyncSession) -> None:
    """Usuwa tagi, których nie używa już żaden wpis."""
    unused = list(await session.scalars(select(Tag).where(~Tag.id.in_(select(EntryTag.tag_id)))))
    for tag in unused:
        await session.delete(tag)
    if unused:
        await session.flush()


async def tag_counts(session: AsyncSession) -> list[tuple[str, int]]:
    rows = await session.execute(
        select(Tag.name, func.count(EntryTag.entry_id))
        .join(EntryTag, EntryTag.tag_id == Tag.id)
        .group_by(Tag.name)
        .order_by(Tag.name)
    )
    return [(name, int(count)) for name, count in rows]
