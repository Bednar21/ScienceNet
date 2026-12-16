"""Odczyt zdjęć zapisanych lokalnie (używane m.in. przy wyborze zdjęcia do wpisu)."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..errors import not_found
from ..models import Image
from .entries import _like


async def get_image(session: AsyncSession, image_id: int) -> Image:
    img = await session.get(Image, image_id)
    if img is None:
        raise not_found(f"zdjęcie o id {image_id}")
    return img


async def list_images(
    session: AsyncSession, *, q: str | None, limit: int, offset: int
) -> tuple[list[Image], int]:
    stmt = select(Image)
    if q:
        pattern = _like(" ".join(q.split()))
        stmt = stmt.where(
            or_(
                Image.title.ilike(pattern, escape="\\"),
                Image.nasa_id.ilike(pattern, escape="\\"),
                Image.description.ilike(pattern, escape="\\"),
            )
        )
    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = await session.scalars(
        stmt.order_by(Image.updated_at.desc(), Image.id.desc()).limit(limit).offset(offset)
    )
    return list(rows), int(total or 0)
