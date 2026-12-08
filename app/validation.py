"""Двухслойный валидатор набора ContentItem.

Слой 1: JSON Schema draft 2020-12 (структурный слой).
Слой 2: межполевые, межзаписные правила и календарная корректность.
Канонические коды соответствуют DATA_CONTRACT.md и expected_validation.json.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

# --- Канонические коды ---------------------------------------------------
ID_FORMAT = "ID_FORMAT"
SLUG_FORMAT = "SLUG_FORMAT"
ID_DUPLICATE = "ID_DUPLICATE"
SLUG_DUPLICATE = "SLUG_DUPLICATE"
KIND_ENUM = "KIND_ENUM"
STATUS_ENUM = "STATUS_ENUM"
TITLE_LENGTH = "TITLE_LENGTH"
SUMMARY_LENGTH = "SUMMARY_LENGTH"
BODY_LENGTH = "BODY_LENGTH"
TITLE_BLANK = "TITLE_BLANK"
BODY_BLANK = "BODY_BLANK"
AUTHOR_TYPE = "AUTHOR_TYPE"
TOPICS_EMPTY = "TOPICS_EMPTY"
TOPICS_DUPLICATE = "TOPICS_DUPLICATE"
TOPIC_ENUM = "TOPIC_ENUM"
TIMESTAMP_FORMAT = "TIMESTAMP_FORMAT"
SOURCE_URL_FORMAT = "SOURCE_URL_FORMAT"
VERSION_TYPE = "VERSION_TYPE"
VERSION_RANGE = "VERSION_RANGE"
REQUIRED = "REQUIRED"
UNKNOWN_FIELD = "UNKNOWN_FIELD"
ITEM_TYPE = "ITEM_TYPE"
CREATED_AFTER_UPDATED = "CREATED_AFTER_UPDATED"
PUBLISHED_AT_REQUIRED = "PUBLISHED_AT_REQUIRED"
DRAFT_PUBLISHED_AT_NOT_NULL = "DRAFT_PUBLISHED_AT_NOT_NULL"
ARCHIVED_PUBLISHED_AT_REQUIRED = "ARCHIVED_PUBLISHED_AT_REQUIRED"
PUBLISHED_AT_OUT_OF_RANGE = "PUBLISHED_AT_OUT_OF_RANGE"
EVENT_START_REQUIRED = "EVENT_START_REQUIRED"
EVENT_END_REQUIRED = "EVENT_END_REQUIRED"
EVENT_TIME_ORDER = "EVENT_TIME_ORDER"
NON_EVENT_START_NOT_NULL = "NON_EVENT_START_NOT_NULL"
NON_EVENT_END_NOT_NULL = "NON_EVENT_END_NOT_NULL"

REQUIRED_FIELDS = [
    "id", "kind", "slug", "title", "summary", "body", "author", "topics",
    "status", "created_at", "updated_at", "published_at", "event_start",
    "event_end", "source_url", "version",
]

TS_FIELDS = ("created_at", "updated_at", "published_at", "event_start", "event_end")

TS_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)


def parse_ts(value: str) -> datetime | None:
    """Парсит RFC 3339 с обязательным смещением и проверкой календаря."""
    if not isinstance(value, str) or not TS_RE.match(value):
        return None
    s = value.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc)


def load_schema(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _ptr(parts: list[Any]) -> str:
    return "/" + "/".join(str(p) for p in parts)


def _map_schema_error(err, item: dict | None) -> tuple[str, str] | None:
    """Маппинг ошибки схемы в канонический (path, code)."""
    path = list(err.absolute_path)
    validator = err.validator
    # путь относительно элемента: первый компонент — индекс
    rel = path[1:] if path else []
    field = rel[0] if rel else None
    val = err.validator_value

    if validator == "required":
        missing = err.message.split("'")[1] if "'" in err.message else None
        if missing:
            return _ptr(path + [missing]), REQUIRED
    if validator == "additionalProperties":
        m = re.search(r"'([^']+)'", err.message)
        if m:
            return _ptr(path + [m.group(1)]), UNKNOWN_FIELD
    if validator == "type":
        if field == "author":
            return _ptr(path), AUTHOR_TYPE
        if field == "version":
            return _ptr(path), VERSION_TYPE
        if field == "source_url":
            return _ptr(path), SOURCE_URL_FORMAT
        if field in TS_FIELDS:
            return _ptr(path), TIMESTAMP_FORMAT
        if not rel:  # корневой тип или элемент
            return _ptr(path), ITEM_TYPE
    if validator == "anyOf":
        # source_url: "" | http(s)-URL; метки времени: date-time | null
        if field == "source_url":
            return _ptr(path), SOURCE_URL_FORMAT
        if field in TS_FIELDS:
            return _ptr(path), TIMESTAMP_FORMAT
    if validator == "minLength":
        if field == "id":
            return _ptr(path), ID_FORMAT
        if field == "slug":
            return _ptr(path), SLUG_FORMAT
        if field == "title":
            return _ptr(path), TITLE_BLANK
        if field == "body":
            return _ptr(path), BODY_BLANK
    if validator == "enum":
        if field == "kind":
            return _ptr(path), KIND_ENUM
        if field == "status":
            return _ptr(path), STATUS_ENUM
        if field == "topics":
            return _ptr(path), TOPIC_ENUM
    if validator == "pattern":
        if field == "id":
            return _ptr(path), ID_FORMAT
        if field == "slug":
            return _ptr(path), SLUG_FORMAT
        if field == "title":
            return _ptr(path), TITLE_BLANK
        if field == "body":
            return _ptr(path), BODY_BLANK
        if field in ("created_at", "updated_at", "published_at", "event_start", "event_end"):
            return _ptr(path), TIMESTAMP_FORMAT
        if field == "source_url":
            return _ptr(path), SOURCE_URL_FORMAT
    if validator == "maxLength":
        if field == "title":
            return _ptr(path), TITLE_LENGTH
        if field == "summary":
            return _ptr(path), SUMMARY_LENGTH
        if field == "body":
            return _ptr(path), BODY_LENGTH
    if validator == "minItems":
        if field == "topics":
            return _ptr(path), TOPICS_EMPTY
    if validator == "uniqueItems":
        if field == "topics":
            return _ptr(path), TOPICS_DUPLICATE
    if validator in ("minimum", "maximum"):
        if field == "version":
            return _ptr(path), VERSION_RANGE
    if validator == "format":
        if field == "source_url":
            return _ptr(path), SOURCE_URL_FORMAT
        if field in ("created_at", "updated_at", "published_at", "event_start", "event_end"):
            return _ptr(path), TIMESTAMP_FORMAT
    return None


def validate_dataset(items: Any, schema: dict) -> list[dict]:
    """Возвращает список диагностик: {index, id, path, code}."""
    errors: list[dict] = []
    if not isinstance(items, list):
        return [{"index": None, "id": None, "path": "", "code": ITEM_TYPE}]

    # Слой 1: схема
    v = Draft202012Validator(schema, format_checker=FormatChecker())
    for err in v.iter_errors(items):
        path = list(err.absolute_path)
        idx = path[0] if path and isinstance(path[0], int) else None
        raw = items[idx] if idx is not None and idx < len(items) else None
        item_id = raw.get("id") if isinstance(raw, dict) else None
        mapped = _map_schema_error(err, raw if isinstance(raw, dict) else None)
        if mapped:
            p, code = mapped
            errors.append({"index": idx, "id": item_id, "path": p, "code": code})
        else:
            # не смаппилось — оставляем как ITEM_TYPE/структурную
            errors.append({"index": idx, "id": item_id,
                           "path": _ptr(path), "code": ITEM_TYPE})

    # Слой 2: кастомные проверки (только для объектов)
    seen_ids: dict[str, int] = {}
    seen_slugs: dict[str, int] = {}
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        item_id = item.get("id")
        idx_path = _ptr([i])

        # bool-версия
        ver = item.get("version")
        if isinstance(ver, bool):
            errors.append({"index": i, "id": item_id, "path": f"{idx_path}/version", "code": VERSION_TYPE})
        # уникальность id/slug
        if isinstance(item_id, str):
            if item_id in seen_ids:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/id", "code": ID_DUPLICATE})
            else:
                seen_ids[item_id] = i
        slug = item.get("slug")
        if isinstance(slug, str):
            if slug in seen_slugs:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/slug", "code": SLUG_DUPLICATE})
            else:
                seen_slugs[slug] = i

        # календарная корректность (pattern уже проверил форму)
        created = item.get("created_at")
        updated = item.get("updated_at")
        published = item.get("published_at")
        ev_start = item.get("event_start")
        ev_end = item.get("event_end")
        created_dt = parse_ts(created) if isinstance(created, str) else None
        updated_dt = parse_ts(updated) if isinstance(updated, str) else None
        published_dt = parse_ts(published) if isinstance(published, str) else None
        ev_start_dt = parse_ts(ev_start) if isinstance(ev_start, str) else None
        ev_end_dt = parse_ts(ev_end) if isinstance(ev_end, str) else None

        if isinstance(created, str) and TS_RE.match(created) and created_dt is None:
            errors.append({"index": i, "id": item_id, "path": f"{idx_path}/created_at", "code": TIMESTAMP_FORMAT})
        if isinstance(updated, str) and TS_RE.match(updated) and updated_dt is None:
            errors.append({"index": i, "id": item_id, "path": f"{idx_path}/updated_at", "code": TIMESTAMP_FORMAT})
        if isinstance(published, str) and TS_RE.match(published) and published_dt is None:
            errors.append({"index": i, "id": item_id, "path": f"{idx_path}/published_at", "code": TIMESTAMP_FORMAT})
        if isinstance(ev_start, str) and TS_RE.match(ev_start) and ev_start_dt is None:
            errors.append({"index": i, "id": item_id, "path": f"{idx_path}/event_start", "code": TIMESTAMP_FORMAT})
        if isinstance(ev_end, str) and TS_RE.match(ev_end) and ev_end_dt is None:
            errors.append({"index": i, "id": item_id, "path": f"{idx_path}/event_end", "code": TIMESTAMP_FORMAT})

        # сравнения — только если обе метки распарсились
        if created_dt and updated_dt and created_dt > updated_dt:
            errors.append({"index": i, "id": item_id, "path": f"{idx_path}/updated_at", "code": CREATED_AFTER_UPDATED})

        status = item.get("status")
        if status == "published":
            if published is None:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/published_at", "code": PUBLISHED_AT_REQUIRED})
            elif published_dt and created_dt and updated_dt:
                if not (created_dt <= published_dt <= updated_dt):
                    errors.append({"index": i, "id": item_id, "path": f"{idx_path}/published_at", "code": PUBLISHED_AT_OUT_OF_RANGE})
        elif status == "draft":
            if published is not None:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/published_at", "code": DRAFT_PUBLISHED_AT_NOT_NULL})
        elif status == "archived":
            if published is None:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/published_at", "code": ARCHIVED_PUBLISHED_AT_REQUIRED})

        kind = item.get("kind")
        if kind == "event":
            if ev_start is None:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/event_start", "code": EVENT_START_REQUIRED})
            if ev_end is None:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/event_end", "code": EVENT_END_REQUIRED})
            if ev_start_dt and ev_end_dt and not (ev_end_dt > ev_start_dt):
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/event_end", "code": EVENT_TIME_ORDER})
        elif kind in ("publication", "news"):
            if ev_start is not None:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/event_start", "code": NON_EVENT_START_NOT_NULL})
            if ev_end is not None:
                errors.append({"index": i, "id": item_id, "path": f"{idx_path}/event_end", "code": NON_EVENT_END_NOT_NULL})

    # уникализация (одна и та же причина — один раз на путь)
    uniq: dict[tuple, dict] = {}
    for e in errors:
        key = (e["index"], e["id"], e["path"], e["code"])
        uniq[key] = e
    return list(uniq.values())
