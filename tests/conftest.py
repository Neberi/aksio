"""Общие фикстуры: приложение на временном хранилище с фиксированными часами."""
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.clock import FixedClock
from app.main import create_app

DATA = Path(__file__).parent.parent / "data"
FIXED_NOW = datetime(2026, 12, 1, 0, 0, 0, tzinfo=timezone.utc)
TOKEN = "test-token-for-aksio-automated-tests"


def make_config(tmp_path: Path, seed: bool = True) -> dict:
    store = tmp_path / "store.json"
    if seed:
        shutil.copy(DATA / "content_seed.json", store)
    else:
        store.write_text("[]", encoding="utf-8")
    return {
        "app": {
            "data_path": str(store),
            "seed_path": str(DATA / "content_seed.json"),
            "schema_path": str(DATA / "content_schema.json"),
        },
        "auth": {"editor_token": TOKEN, "secret_key": "test-secret-for-aksio-automated-tests-32chars", "session_max_age": 3600},
    }


@pytest.fixture
def client(tmp_path):
    app = create_app(make_config(tmp_path), clock=FixedClock(FIXED_NOW))
    return TestClient(app)


@pytest.fixture
def editor(client):
    r = client.post("/editor/login", data={"token": TOKEN})
    assert r.status_code == 200
    csrf = client.cookies.get("aksio_csrf")
    assert csrf
    client.headers.update({"X-CSRF-Token": csrf})
    return client


@pytest.fixture
def expected_public():
    return json.loads((DATA / "expected_public.json").read_text(encoding="utf-8"))


@pytest.fixture
def new_item():
    return {
        "id": "test-5000", "kind": "news", "slug": "fresh-news", "title": "Свежая новость",
        "summary": "Коротко", "body": "Текст новости", "author": "Редактор",
        "topics": ["values"], "status": "draft",
        "created_at": "2026-11-01T10:00:00Z", "updated_at": "2026-11-01T10:00:00Z",
        "published_at": None, "event_start": None, "event_end": None,
        "source_url": "", "version": 1,
    }
