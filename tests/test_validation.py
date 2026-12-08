"""Сверка валидатора с expected_validation.json."""
import json
from pathlib import Path

import pytest

from app.validation import load_schema, validate_dataset

DATA = Path(__file__).parent.parent / "data"


def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def test_seed_is_valid():
    schema = load_schema(DATA / "content_schema.json")
    seed = _load("content_seed.json")
    errors = validate_dataset(seed, schema)
    assert errors == [], f"seed должен быть валиден, получено: {errors}"
    assert len(seed) == 18


def test_invalid_matches_expected():
    schema = load_schema(DATA / "content_schema.json")
    invalid = _load("content_invalid.json")
    expected = _load("expected_validation.json")
    assert len(invalid) == expected["expected_record_count"] == 34

    got = validate_dataset(invalid, schema)
    got_set = {(e["index"], e["id"], e["path"], e["code"]) for e in got}
    exp_set = {(e["index"], e["id"], e["path"], e["code"]) for e in expected["errors"]}

    assert len(got) == expected["expected_error_count"] == 34
    missing = exp_set - got_set
    extra = got_set - exp_set
    assert not missing, f"Не найдены ожидаемые ошибки: {sorted(missing)}"
    assert not extra, f"Лишние ошибки: {sorted(extra)}"
