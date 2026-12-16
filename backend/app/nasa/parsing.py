"""Sprawdzanie i normalizacja odpowiedzi NASA Image and Video Library.

Odpowiedź /search ma format Collection+JSON:
collection.items[] -> {href, data: [ {nasa_id, title, ...} ], links: [ {href, rel, render} ]}
Kolejność linków NIE jest stała, więc warianty rozpoznajemy po nazwie pliku (~thumb, ~small...).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit, urlunsplit

VARIANT_RE = re.compile(r"~(thumb|small|medium|large|orig)\.(jpe?g|png|gif|webp)$", re.IGNORECASE)
NASA_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._\-~()+,]{0,199}$")
BROWSER_IMAGE_EXT = re.compile(r"\.(jpe?g|png|gif|webp)$", re.IGNORECASE)


class NasaResponseInvalid(ValueError):
    """Odpowiedź NASA nie ma oczekiwanej struktury."""


@dataclass
class ParsedImage:
    nasa_id: str
    title: str
    description: str | None = None
    date_created: str | None = None
    center: str | None = None
    keywords: list[str] = field(default_factory=list)
    photographer: str | None = None
    secondary_creator: str | None = None
    location: str | None = None
    variants: dict[str, str] = field(default_factory=dict)


@dataclass
class ParsedSearch:
    total_hits: int
    images: list[ParsedImage]
    skipped: int


def normalize_asset_url(href: Any, allowed_hosts: frozenset[str]) -> str | None:
    """Zwraca adres HTTPS na dozwolonym hoście NASA albo None.

    /asset zwraca adresy http:// — dla dokładnie wskazanych hostów NASA podnosimy je do https.
    Każdy inny host, port, dane logowania w URL lub schemat są odrzucane.
    """
    if not isinstance(href, str) or len(href) > 2000:
        return None
    try:
        parts = urlsplit(href.strip())
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    host = (parts.hostname or "").lower()
    if host not in allowed_hosts or parts.username or parts.password:
        return None
    if parts.port not in (None, 80, 443):
        return None
    path = parts.path.replace(" ", "%20")
    return urlunsplit(("https", host, path, parts.query, ""))


def _str(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        value = str(value)
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value[:limit] if value else None


def extract_variants(links: Any, allowed_hosts: frozenset[str]) -> dict[str, str]:
    variants: dict[str, str] = {}
    if not isinstance(links, list):
        return variants
    preview_link: str | None = None
    for link in links:
        if not isinstance(link, dict):
            continue
        url = normalize_asset_url(link.get("href"), allowed_hosts)
        if url is None:
            continue
        path = urlsplit(url).path
        match = VARIANT_RE.search(path)
        if match:
            variants.setdefault(match.group(1).lower(), url)
        elif link.get("rel") == "preview" and BROWSER_IMAGE_EXT.search(path):
            preview_link = preview_link or url
    if preview_link and not variants:
        # Brak nazw ~thumb/~small: jedyny odpowiedni wariant to link rel=preview.
        variants["preview_link"] = preview_link
    return variants


def variants_from_asset(payload: Any, allowed_hosts: frozenset[str]) -> dict[str, str]:
    try:
        items = payload["collection"]["items"]
    except (KeyError, TypeError) as exc:
        raise NasaResponseInvalid("Brak collection.items w odpowiedzi /asset") from exc
    if not isinstance(items, list):
        raise NasaResponseInvalid("collection.items nie jest listą")
    links = [{"href": it.get("href")} for it in items if isinstance(it, dict)]
    return extract_variants(links, allowed_hosts)


def parse_image_item(item: Any, allowed_hosts: frozenset[str]) -> ParsedImage | None:
    if not isinstance(item, dict):
        return None
    data = item.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return None
    d = data[0]
    if d.get("media_type") != "image":
        return None
    nasa_id = _str(d.get("nasa_id"), 200)
    if not nasa_id or not NASA_ID_RE.match(nasa_id):
        return None
    keywords_raw = d.get("keywords") or []
    if isinstance(keywords_raw, str):
        keywords_raw = [keywords_raw]
    keywords = []
    if isinstance(keywords_raw, list):
        for kw in keywords_raw[:50]:
            k = _str(kw, 200)
            if k and k not in keywords:
                keywords.append(k)
    return ParsedImage(
        nasa_id=nasa_id,
        title=_str(d.get("title"), 1000) or nasa_id,
        description=_str(d.get("description"), 20000),
        date_created=_str(d.get("date_created"), 64),
        center=_str(d.get("center"), 100),
        keywords=keywords,
        photographer=_str(d.get("photographer"), 500),
        secondary_creator=_str(d.get("secondary_creator"), 500),
        location=_str(d.get("location"), 500),
        variants=extract_variants(item.get("links"), allowed_hosts),
    )


def parse_search(payload: Any, allowed_hosts: frozenset[str]) -> ParsedSearch:
    if not isinstance(payload, dict) or not isinstance(payload.get("collection"), dict):
        raise NasaResponseInvalid("Brak obiektu collection")
    col = payload["collection"]
    items = col.get("items")
    if not isinstance(items, list):
        raise NasaResponseInvalid("collection.items nie jest listą")
    meta = col.get("metadata")
    total = meta.get("total_hits") if isinstance(meta, dict) else None
    if not isinstance(total, int) or isinstance(total, bool) or total < 0:
        raise NasaResponseInvalid("Brak poprawnego metadata.total_hits")
    images: list[ParsedImage] = []
    seen: set[str] = set()
    skipped = 0
    for raw in items:
        img = parse_image_item(raw, allowed_hosts)
        if img is None or img.nasa_id in seen:
            skipped += 1
            continue
        seen.add(img.nasa_id)
        images.append(img)
    return ParsedSearch(total_hits=total, images=images, skipped=skipped)
