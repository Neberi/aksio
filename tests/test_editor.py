"""Редактор: авторизация, CRUD, версии и переходы состояний."""


def test_requires_auth(client):
    assert client.get("/editor/api/items").status_code == 401
    assert client.post("/editor/api/items", json={}).status_code == 401


def test_bad_login(client):
    assert client.post("/editor/login", data={"token": "wrong"}).status_code == 401


def test_create_valid(editor, new_item):
    r = editor.post("/editor/api/items", json=new_item)
    assert r.status_code == 201
    assert r.json()["status"] == "draft"
    assert r.json()["version"] == 1
    assert r.json()["published_at"] is None
    assert editor.get("/editor/api/items").json()["count"] == 19


def test_create_invalid_returns_codes(editor, new_item):
    new_item["slug"] = "Bad Slug"
    r = editor.post("/editor/api/items", json=new_item)
    assert r.status_code == 422
    codes = {e["code"] for e in r.json()["errors"]}
    assert "SLUG_FORMAT" in codes
    assert editor.get("/editor/api/items").json()["count"] == 18


def test_create_duplicate_slug(editor, new_item):
    new_item["slug"] = "istoriya-idey"
    r = editor.post("/editor/api/items", json=new_item)
    assert r.status_code == 422
    assert any(e["code"] == "SLUG_DUPLICATE" for e in r.json()["errors"])


def test_update_bumps_version(editor):
    before = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-001")
    r = editor.put("/editor/api/items/pub-001", json={"expected_version": before["version"], "title": "Новый заголовок"})
    assert r.status_code == 200
    assert r.json()["version"] == before["version"] + 1
    assert r.json()["title"] == "Новый заголовок"


def test_update_noop_keeps_version(editor):
    item = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-001")
    r = editor.put("/editor/api/items/pub-001", json={"expected_version": item["version"], "title": item["title"]})
    assert r.status_code == 200
    assert r.json()["version"] == item["version"]
    assert r.json()["updated_at"] == item["updated_at"]


def test_update_stale_version_conflict(editor):
    item = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-001")
    first = editor.put("/editor/api/items/pub-001", json={"expected_version": item["version"], "title": "Изменение А"})
    second = editor.put("/editor/api/items/pub-001", json={"expected_version": item["version"], "title": "Изменение Б"})
    assert first.status_code == 200
    assert second.status_code == 409
    current = editor.get("/editor/api/items").json()["items"]
    saved = next(i for i in current if i["id"] == "pub-001")
    assert saved["title"] == "Изменение А"
    assert saved["version"] == item["version"] + 1


def test_update_duplicate_slug_rejected_for_full_dataset(editor):
    item = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-002")
    r = editor.put("/editor/api/items/pub-002", json={"expected_version": item["version"], "slug": "cennosti-obrazovaniya"})
    assert r.status_code == 422
    assert any(e["code"] == "SLUG_DUPLICATE" for e in r.json()["errors"])
    unchanged = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-002")
    assert unchanged["slug"] == item["slug"]


def test_update_missing_404(editor):
    assert editor.put("/editor/api/items/missing-9999", json={"expected_version": 1, "title": "x"}).status_code == 404


def test_update_requires_expected_version(editor):
    assert editor.put("/editor/api/items/pub-001", json={"title": "x"}).status_code == 400


def test_publish_archive_restore_lifecycle(editor, new_item):
    created = editor.post("/editor/api/items", json=new_item).json()
    item_id = created["id"]
    publish = editor.post(f"/editor/api/items/{item_id}/publish", json={"expected_version": 1})
    assert publish.status_code == 200
    assert publish.json()["status"] == "published"
    assert publish.json()["version"] == 2

    archive = editor.post(f"/editor/api/items/{item_id}/archive", json={"expected_version": 2})
    assert archive.status_code == 200
    assert archive.json()["status"] == "archived"
    assert archive.json()["published_at"] == publish.json()["published_at"]

    restore = editor.post(f"/editor/api/items/{item_id}/restore", json={"expected_version": 3})
    assert restore.status_code == 200
    assert restore.json()["status"] == "draft"
    assert restore.json()["published_at"] is None
    assert restore.json()["version"] == 4


def test_publish_makes_visible(editor, new_item):
    editor.post("/editor/api/items", json=new_item)
    assert "fresh-news" not in {i["slug"] for i in editor.get("/api/items").json()["items"]}
    r = editor.post("/editor/api/items/test-5000/publish", json={"expected_version": 1})
    assert r.status_code == 200
    assert r.json()["published_at"] == "2026-12-01T00:00:00Z"
    assert "fresh-news" in {i["slug"] for i in editor.get("/api/items").json()["items"]}


def test_server_managed_fields_cannot_be_changed_via_put(editor):
    item = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-001")
    r = editor.put("/editor/api/items/pub-001", json={"expected_version": item["version"], "status": "archived"})
    assert r.status_code == 400
    unchanged = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-001")
    assert unchanged == item


def test_editor_login_page_and_dashboard(editor, client):
    assert client.get("/editor/login").status_code == 200
    assert editor.get("/editor/").status_code == 200


def test_direct_mutations_require_authentication(client):
    assert client.put("/editor/api/items/pub-001", json={"expected_version": 1, "title": "x"}).status_code == 401
    assert client.post("/editor/api/items/pub-001/publish", json={"expected_version": 1}).status_code == 401
    assert client.post("/editor/api/import", json=[]).status_code == 401


def test_mutating_request_requires_csrf_token(editor):
    item = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-001")
    csrf = editor.headers.pop("X-CSRF-Token")
    try:
        response = editor.put("/editor/api/items/pub-001", json={"expected_version": item["version"], "title": "Без CSRF"})
    finally:
        editor.headers.update({"X-CSRF-Token": csrf})
    assert response.status_code == 403
    unchanged = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-001")
    assert unchanged == item


def test_logout_ends_session(editor):
    response = editor.post("/editor/logout")
    assert response.status_code == 200
    assert editor.get("/editor/api/items").status_code == 401


def test_invalid_status_transition_is_rejected(editor):
    item = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-008")
    response = editor.post("/editor/api/items/pub-008/archive", json={"expected_version": item["version"]})
    assert response.status_code == 409
    unchanged = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-008")
    assert unchanged == item


def test_editor_html_uses_russian_labels_and_errors(editor):
    html = editor.get("/editor/").text
    assert "Черновик" in html and "Опубликовано" in html
    assert "Публикация" in html and "Образование" in html
    assert "Короткий адрес записи" in html
    assert ">draft<" not in html and ">published<" not in html
    assert "validationMessages" in html
    assert "Запись уже изменилась" in html


def test_editor_does_not_show_redundant_create_button(editor):
    html = editor.get("/editor/").text
    assert 'id="new-item"' not in html
    assert ">Создать</button>" not in html
    assert 'type="submit">Сохранить</button>' in html


def test_delete_item(editor):
    before = editor.get("/editor/api/items").json()
    item = next(i for i in before["items"] if i["id"] == "pub-001")
    response = editor.request("DELETE",
        "/editor/api/items/pub-001",
        json={"expected_version": item["version"]},
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True, "id": "pub-001"}
    after = editor.get("/editor/api/items").json()
    assert after["count"] == before["count"] - 1
    assert "pub-001" not in {i["id"] for i in after["items"]}


def test_delete_item_rejects_stale_version(editor):
    item = next(i for i in editor.get("/editor/api/items").json()["items"] if i["id"] == "pub-001")
    editor.put("/editor/api/items/pub-001", json={
        "expected_version": item["version"], "title": "Обновлённый заголовок"
    })
    response = editor.request("DELETE",
        "/editor/api/items/pub-001",
        json={"expected_version": item["version"]},
    )
    assert response.status_code == 409
    assert any(i["id"] == "pub-001" for i in editor.get("/editor/api/items").json()["items"])


def test_delete_item_missing(editor):
    response = editor.request("DELETE", "/editor/api/items/missing-999", json={"expected_version": 1})
    assert response.status_code == 404


def test_delete_requires_authentication(client):
    response = client.request("DELETE", "/editor/api/items/pub-001", json={"expected_version": 1})
    assert response.status_code == 401


def test_editor_shows_delete_action(editor):
    html = editor.get("/editor/").text
    assert 'class="small secondary delete"' in html
    assert 'method: "DELETE"' in html
