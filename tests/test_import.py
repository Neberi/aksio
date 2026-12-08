"""Пакетный импорт: полная атомарная замена набора контента."""
import json
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"


def _fresh(n, start=6000):
    out = []
    for k in range(n):
        out.append({
            "id": f"imp-{start + k}", "kind": "publication", "slug": f"imported-{k}",
            "title": f"Импорт {k}", "summary": "s", "body": "b", "author": "a",
            "topics": ["values"], "status": "draft",
            "created_at": "2026-11-01T10:00:00Z", "updated_at": "2026-11-01T10:00:00Z",
            "published_at": None, "event_start": None, "event_end": None,
            "source_url": "", "version": 1,
        })
    return out


def test_import_valid_replaces_entire_dataset(editor):
    batch = _fresh(3)
    r = editor.post("/editor/api/import", json=batch)
    assert r.status_code == 200
    assert r.json() == {"imported": 3, "total": 3}
    stored = editor.get("/editor/api/items").json()["items"]
    assert [item["id"] for item in stored] == [item["id"] for item in batch]
    assert not any(item["id"] == "pub-001" for item in stored)


def test_import_invalid_is_atomic(editor):
    before = editor.get("/editor/api/items").json()["items"]
    invalid = json.loads((DATA / "content_invalid.json").read_text(encoding="utf-8"))
    r = editor.post("/editor/api/import", json=invalid)
    assert r.status_code == 422
    assert r.json()["errors"]
    assert editor.get("/editor/api/items").json()["items"] == before


def test_import_mixed_rejected_entirely(editor):
    batch = _fresh(2)
    batch[1]["kind"] = "video"
    before = editor.get("/editor/api/items").json()["items"]
    r = editor.post("/editor/api/import", json=batch)
    assert r.status_code == 422
    assert editor.get("/editor/api/items").json()["items"] == before


def test_import_duplicate_inside_payload_rejected(editor):
    batch = _fresh(2)
    batch[1]["id"] = batch[0]["id"]
    r = editor.post("/editor/api/import", json=batch)
    assert r.status_code == 422
    assert any(e["code"] == "ID_DUPLICATE" for e in r.json()["errors"])
    assert editor.get("/editor/api/items").json()["count"] == 18


def test_import_requires_list(editor):
    assert editor.post("/editor/api/import", json={"a": 1}).status_code == 422


def test_reimport_same_dataset_is_idempotent(editor):
    batch = _fresh(2)
    first = editor.post("/editor/api/import", json=batch)
    second = editor.post("/editor/api/import", json=batch)
    assert first.status_code == second.status_code == 200
    assert editor.get("/editor/api/items").json()["items"] == batch


def test_backup_restore_into_new_storage(editor, tmp_path):
    from app.backup import create_backup, restore_backup
    from app.storage import Storage
    from app.validation import load_schema

    app = editor.app
    backup_path = tmp_path / "backups" / "content.json"
    create_backup(app.state.storage, backup_path)

    new_path = tmp_path / "restored" / "store.json"
    fresh_storage = Storage(new_path)
    restored_count = restore_backup(fresh_storage, backup_path, app.state.schema)
    assert restored_count == 18
    assert fresh_storage.all() == app.state.storage.all()


def test_invalid_backup_does_not_replace_storage(editor, tmp_path):
    from app.backup import restore_backup
    import pytest

    backup_path = tmp_path / "invalid-backup.json"
    backup_path.write_text('[{"id":"bad"}]', encoding="utf-8")
    before = editor.app.state.storage.all()
    with pytest.raises(ValueError):
        restore_backup(editor.app.state.storage, backup_path, editor.app.state.schema)
    assert editor.app.state.storage.all() == before
