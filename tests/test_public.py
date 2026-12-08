"""Публичная часть: видимость, порядок, поиск, фильтры, пагинация, проекция."""


def _all(client, **params):
    params.setdefault("page_size", 50)
    r = client.get("/api/items", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_public_list_matches_expected(client, expected_public):
    body = _all(client)
    assert [i["id"] for i in body["items"]] == expected_public["public_ids"]
    assert body["total"] == body["count"] == len(expected_public["public_ids"])


def test_default_pagination_matches_defaults(client, expected_public):
    d = expected_public["defaults"]
    body = client.get("/api/items").json()
    assert (body["page"], body["page_size"]) == (d["page"], d["page_size"])
    assert [i["id"] for i in body["items"]] == expected_public["public_ids"][: d["page_size"]]
    assert body["total"] == len(expected_public["public_ids"])


def test_second_page(client, expected_public):
    body = _all(client, page=2, page_size=5)
    assert [i["id"] for i in body["items"]] == expected_public["public_ids"][5:10]
    beyond = _all(client, page=99, page_size=5)
    assert beyond["items"] == [] and beyond["total"] == 12


def test_hidden_items_not_exposed(client, expected_public):
    body = _all(client)
    ids = {i["id"] for i in body["items"]}
    assert not ids & set(expected_public["hidden_ids"])
    assert {i["slug"] for i in body["items"]} == set(expected_public["public_slugs"])


def test_filters(client):
    news = _all(client, kind="news")
    assert {i["kind"] for i in news["items"]} == {"news"} and news["total"] == 3
    hist = _all(client, topic="history")
    assert {i["id"] for i in hist["items"]} == {"pub-002", "pub-006", "event-001"}
    both = _all(client, kind="event", topic="history")
    assert [i["id"] for i in both["items"]] == ["event-001"]


def test_bad_parameters_return_400(client):
    for params in ({"page": "0"}, {"page": "abc"}, {"page": "-1"}, {"page_size": "0"},
                   {"page_size": "101"}, {"page_size": "x"}, {"kind": "article"}, {"topic": "python"}):
        assert client.get("/api/items", params=params).status_code == 400, params
        assert client.get("/api/search", params=params).status_code == 400, params


def test_summary_projection_is_public_only(client):
    item = _all(client)["items"][0]
    assert set(item) == {"id", "kind", "slug", "title", "summary", "topics", "published_at"}


def test_detail_cases(client, expected_public):
    for case in expected_public["detail_cases"]:
        r = client.get(f"/api/items/{case['slug']}")
        assert r.status_code == case["expected_status"], case
        if "expected_id" in case:
            assert r.json()["id"] == case["expected_id"]
        assert client.get(f"/items/{case['slug']}").status_code == case["expected_status"]


def test_html_pages(client, expected_public):
    assert client.get("/").status_code == 200
    r = client.get(f"/items/{expected_public['public_slugs'][0]}")
    assert r.status_code == 200
    assert "<h1>" in r.text
    assert client.get("/", params={"page": "0"}).status_code == 400


def test_script_text_is_escaped(client):
    r = client.get("/items/etika-issledovaniya")
    assert r.status_code == 200
    assert "<script>alert" not in r.text
    assert "&lt;script&gt;" in r.text


def test_search_cases(client, expected_public):
    for case in expected_public["search_cases"]:
        ids = {i["id"] for i in _all(client, q=case["q"])["items"]}
        for want in case["must_include"]:
            assert want in ids, case
        for bad in case.get("must_exclude", []):
            assert bad not in ids, case
        api = {i["id"] for i in client.get("/api/search", params={"q": case["q"], "page_size": 50}).json()["items"]}
        assert api == ids


def test_create_cannot_publish_client_side(editor, new_item):
    new_item.update(status="published", published_at="2027-01-01T00:00:00Z",
                    updated_at="2027-01-02T00:00:00Z")
    created = editor.post("/editor/api/items", json=new_item)
    assert created.status_code == 201
    assert created.json()["status"] == "draft"
    assert created.json()["published_at"] is None


def test_future_published_item_is_not_public(editor):
    items = editor.app.state.storage.all()
    item = next(i for i in items if i["id"] == "pub-001")
    item["published_at"] = "2027-01-01T00:00:00Z"
    item["updated_at"] = "2027-01-02T00:00:00Z"
    editor.app.state.storage.replace_all(items)
    assert editor.get("/api/items/cennosti-obrazovaniya").status_code == 404


def test_page_size_above_contract_limit_returns_400(client):
    assert client.get("/api/items", params={"page_size": 51}).status_code == 400


def test_detail_api_hides_editor_fields(client, expected_public):
    slug = expected_public["public_slugs"][0]
    item = client.get(f"/api/items/{slug}").json()
    assert "body" in item
    assert "author" in item
    assert "status" not in item
    assert "created_at" not in item
    assert "updated_at" not in item
    assert "version" not in item


def test_required_static_pages_are_available(client):
    for path, title in [
        ("/about", "Об Институте"),
        ("/directions", "Направления деятельности"),
        ("/contacts", "Контакты"),
        ("/materials", "Публикации"),
        ("/news", "Новости"),
        ("/events", "Мероприятия"),
    ]:
        response = client.get(path)
        assert response.status_code == 200, path
        assert title in response.text


def test_static_sections_mark_unverified_content(client):
    response = client.get("/about")
    assert "требует подтверждения" in response.text


def test_public_html_uses_russian_labels_for_data_values(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.text
    assert "Все виды" in html and "Все темы" in html
    assert "Публикация" in html or "Новость" in html
    assert "Образование" in html or "История" in html
    assert ">publication<" not in html
    assert ">education<" not in html
