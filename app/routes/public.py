"""Публичные маршруты: только опубликованные записи, видимые на текущий момент."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from ..listing import ListingError, ListParams, apply_filters, paginate, parse_params
from ..models import ItemDetail, ItemSummary
from ..search import search as run_search
from ..validation import parse_ts

router = APIRouter()


def public_items(request: Request) -> list[dict]:
    """published и published_at <= now; порядок: published_at desc, затем id asc."""
    now = request.app.state.clock.now()
    out = []
    for it in request.app.state.storage.all():
        if it.get("status") != "published":
            continue
        dt = parse_ts(it.get("published_at") or "")
        if dt is None or dt > now:
            continue
        out.append(it)
    out.sort(key=lambda s: s["id"])
    out.sort(key=lambda s: parse_ts(s["published_at"]), reverse=True)
    return out


def _summary(it: dict) -> dict:
    """Публичная проекция списка: без status/created_at/updated_at/version/body."""
    return ItemSummary(**{k: it[k] for k in ItemSummary.model_fields}).model_dump()


def _params(q, kind, topic, page, page_size) -> ListParams:
    try:
        return parse_params(q, kind, topic, page, page_size)
    except ListingError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _select(request: Request, params: ListParams) -> tuple[list[dict], int]:
    """Поиск + фильтры -> (элементы текущей страницы, total до пагинации)."""
    items = public_items(request)
    if params.q:
        items = run_search(items, params.q)
    items = apply_filters(items, params)
    return paginate(items, params.page, params.page_size), len(items)


def _listing(request: Request, params: ListParams) -> dict:
    page_items, total = _select(request, params)
    return {
        "q": params.q, "kind": params.kind, "topic": params.topic,
        "page": params.page, "page_size": params.page_size,
        "total": total, "count": len(page_items),
        "items": [_summary(i) for i in page_items],
    }


@router.get("/", response_class=HTMLResponse)
def index(request: Request, q: str | None = None, kind: str | None = None,
          topic: str | None = None, page: str | None = None, page_size: str | None = None):
    params = _params(q, kind, topic, page, page_size)
    page_items, total = _select(request, params)
    last_page = max(1, -(-total // params.page_size))
    return request.app.state.templates.TemplateResponse(
        request, "index.html",
        {"items": page_items, "q": params.q, "kind": params.kind or "", "topic": params.topic or "",
         "page": params.page, "page_size": params.page_size, "total": total,
         "last_page": last_page},
    )


@router.get("/about", response_class=HTMLResponse)
def about_page(request: Request):
    return request.app.state.templates.TemplateResponse(request, "page.html", {"page": request.app.state.pages["about"]})


@router.get("/directions", response_class=HTMLResponse)
def directions_page(request: Request):
    return request.app.state.templates.TemplateResponse(request, "page.html", {"page": request.app.state.pages["directions"]})


@router.get("/contacts", response_class=HTMLResponse)
def contacts_page(request: Request):
    return request.app.state.templates.TemplateResponse(request, "page.html", {"page": request.app.state.pages["contacts"]})


def _kind_page(request: Request, kind: str, title: str):
    params = _params(None, kind, None, None, None)
    page_items, total = _select(request, params)
    return request.app.state.templates.TemplateResponse(
        request, "index.html",
        {"items": page_items, "q": "", "kind": kind, "topic": "", "page": 1,
         "page_size": params.page_size, "total": total, "last_page": 1, "section_title": title},
    )


@router.get("/materials", response_class=HTMLResponse)
def materials_page(request: Request):
    return _kind_page(request, "publication", "Публикации")


@router.get("/news", response_class=HTMLResponse)
def news_page(request: Request):
    return _kind_page(request, "news", "Новости")


@router.get("/events", response_class=HTMLResponse)
def events_page(request: Request):
    return _kind_page(request, "event", "Мероприятия")


@router.get("/items/{slug}", response_class=HTMLResponse)
def detail(request: Request, slug: str):
    item = next((i for i in public_items(request) if i["slug"] == slug), None)
    if item is None:
        raise HTTPException(status_code=404, detail="not found")
    return request.app.state.templates.TemplateResponse(request, "detail.html", {"item": item})


@router.get("/api/items")
def api_items(request: Request, q: str | None = None, kind: str | None = None,
              topic: str | None = None, page: str | None = None, page_size: str | None = None):
    return _listing(request, _params(q, kind, topic, page, page_size))


@router.get("/api/items/{slug}")
def api_item(request: Request, slug: str):
    item = next((i for i in public_items(request) if i["slug"] == slug), None)
    if item is None:
        raise HTTPException(status_code=404, detail="not found")
    return ItemDetail(**{k: item[k] for k in ItemDetail.model_fields}).model_dump()


@router.get("/api/search")
def api_search(request: Request, q: str | None = None, kind: str | None = None,
               topic: str | None = None, page: str | None = None, page_size: str | None = None):
    return _listing(request, _params(q, kind, topic, page, page_size))
