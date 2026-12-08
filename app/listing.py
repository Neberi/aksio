"""Фильтры и пагинация публичного списка (без зависимости от FastAPI).

Ошибки параметров — ListingError (маршруты превращают её в HTTP 400).
Значения по умолчанию соответствуют expected_public.json: page=1, page_size=10.
"""
from __future__ import annotations

from dataclasses import dataclass

KINDS = ("publication", "news", "event")
TOPICS = ("education", "history", "values", "society")
DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 50


class ListingError(ValueError):
    """Некорректный параметр запроса."""


@dataclass(frozen=True)
class ListParams:
    q: str
    kind: str | None
    topic: str | None
    page: int
    page_size: int


def _positive_int(name: str, raw: str | None, default: int, maximum: int | None = None) -> int:
    if raw is None or raw == "":
        return default
    raw = raw.strip()
    if not raw.isascii() or not raw.isdigit():
        raise ListingError(f"{name} must be a positive integer")
    value = int(raw)
    if value < 1:
        raise ListingError(f"{name} must be >= 1")
    if maximum is not None and value > maximum:
        raise ListingError(f"{name} must be <= {maximum}")
    return value


def parse_params(q: str | None = None, kind: str | None = None, topic: str | None = None,
                 page: str | None = None, page_size: str | None = None) -> ListParams:
    kind = kind or None
    topic = topic or None
    if kind is not None and kind not in KINDS:
        raise ListingError(f"unknown kind: {kind!r}")
    if topic is not None and topic not in TOPICS:
        raise ListingError(f"unknown topic: {topic!r}")
    return ListParams(
        q=q or "",
        kind=kind,
        topic=topic,
        page=_positive_int("page", page, DEFAULT_PAGE),
        page_size=_positive_int("page_size", page_size, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE),
    )


def apply_filters(items: list[dict], params: ListParams) -> list[dict]:
    out = items
    if params.kind:
        out = [i for i in out if i.get("kind") == params.kind]
    if params.topic:
        out = [i for i in out if params.topic in i.get("topics", [])]
    return out


def paginate(items: list[dict], page: int, page_size: int) -> list[dict]:
    start = (page - 1) * page_size
    return items[start:start + page_size]
