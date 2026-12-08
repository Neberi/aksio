"""Фильтры и пагинация (чистая логика, без HTTP)."""
import pytest

from app.listing import ListingError, apply_filters, paginate, parse_params


def test_defaults():
    p = parse_params()
    assert (p.q, p.kind, p.topic, p.page, p.page_size) == ("", None, None, 1, 10)


@pytest.mark.parametrize("kw", [
    {"page": "0"}, {"page": "1.5"}, {"page": "-2"}, {"page": "٣"}, {"page_size": "0"},
    {"page_size": "101"}, {"kind": "video"}, {"topic": "x"},
])
def test_bad_params(kw):
    with pytest.raises(ListingError):
        parse_params(**kw)


def test_filter_and_paginate():
    items = [{"id": str(i), "kind": "news" if i % 2 else "event", "topics": ["values"]} for i in range(7)]
    p = parse_params(kind="news", page="2", page_size="2")
    found = apply_filters(items, p)
    assert [i["id"] for i in found] == ["1", "3", "5"]
    assert [i["id"] for i in paginate(found, p.page, p.page_size)] == ["5"]
