"""Маршруты редактора: вход, CRUD, переходы состояний и атомарный импорт."""
from __future__ import annotations

import copy
import secrets
from typing import Any

from fastapi import APIRouter, Body, Depends, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse

from ..auth import COOKIE_NAME, CSRF_COOKIE_NAME, check_token, issue_session, require_editor
from ..validation import validate_dataset

router = APIRouter(prefix="/editor")


class MutationRejected(Exception):
    def __init__(self, errors: list[dict]):
        self.errors = errors


def _reject(errors: list[dict]) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": "validation failed", "errors": errors})


def _validate_or_raise(request: Request, items: list[dict]) -> None:
    errors = validate_dataset(items, request.app.state.schema)
    if errors:
        raise MutationRejected(errors)


def _find(items: list[dict], item_id: str) -> tuple[int, dict]:
    pos = next((i for i, item in enumerate(items) if item.get("id") == item_id), None)
    if pos is None:
        raise HTTPException(status_code=404, detail="not found")
    return pos, items[pos]


def _check_expected_version(item: dict, expected_version: Any) -> None:
    if isinstance(expected_version, bool) or not isinstance(expected_version, int) or expected_version < 1:
        raise HTTPException(status_code=400, detail="expected_version must be a positive integer")
    if item.get("version") != expected_version:
        raise HTTPException(status_code=409, detail="version conflict; reload the item")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return request.app.state.templates.TemplateResponse(request, "login.html", {})


@router.post("/login")
def login(request: Request, response: Response, token: str = Form(...)):
    cfg = request.app.state.config["auth"]
    if not check_token(token, cfg["editor_token"]):
        raise HTTPException(status_code=401, detail="invalid token")
    csrf_token = secrets.token_urlsafe(32)
    secure = bool(cfg.get("cookie_secure", False))
    max_age = cfg.get("session_max_age", 3600)
    response.set_cookie(
        COOKIE_NAME, issue_session(cfg["secret_key"], csrf_token),
        httponly=True, secure=secure, samesite="lax", max_age=max_age, path="/",
    )
    response.set_cookie(
        CSRF_COOKIE_NAME, csrf_token,
        httponly=False, secure=secure, samesite="lax", max_age=max_age, path="/",
    )
    return {"ok": True}


@router.post("/logout", dependencies=[Depends(require_editor)])
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/", response_class=HTMLResponse, dependencies=[Depends(require_editor)])
def dashboard(request: Request):
    items = request.app.state.storage.all()
    return request.app.state.templates.TemplateResponse(request, "editor.html", {"items": items})


@router.get("/api/items", dependencies=[Depends(require_editor)])
def list_items(request: Request):
    items = request.app.state.storage.all()
    return {"count": len(items), "items": items}


@router.post("/api/items", status_code=201, dependencies=[Depends(require_editor)])
def create_item(request: Request, payload: dict = Body(...)):
    """Создаёт запись как черновик; системные поля назначает сервер."""
    storage = request.app.state.storage
    now = request.app.state.clock.now_iso()
    item = copy.deepcopy(payload)
    item.update(status="draft", version=1, published_at=None, created_at=now, updated_at=now)

    def operation(items: list[dict]):
        items.append(item)
        _validate_or_raise(request, items)
        return item

    try:
        return storage.transact(operation)
    except MutationRejected as exc:
        return _reject(exc.errors)


@router.put("/api/items/{item_id}", dependencies=[Depends(require_editor)])
def update_item(request: Request, item_id: str, payload: dict = Body(...)):
    """Частичное обновление с обязательным optimistic locking."""
    if "expected_version" not in payload:
        raise HTTPException(status_code=400, detail="expected_version is required")
    expected_version = payload.pop("expected_version")
    storage = request.app.state.storage

    def operation(items: list[dict]):
        pos, current = _find(items, item_id)
        _check_expected_version(current, expected_version)
        server_managed = {"id", "created_at", "updated_at", "version", "status", "published_at"}
        forbidden = server_managed.intersection(payload)
        if forbidden:
            raise HTTPException(
                status_code=400,
                detail=f"server-managed fields cannot be changed through PUT: {', '.join(sorted(forbidden))}",
            )
        merged = copy.deepcopy(current)
        merged.update(payload)
        merged["id"] = current["id"]
        merged["created_at"] = current["created_at"]
        if merged == current:
            return current
        merged["version"] = current["version"] + 1
        merged["updated_at"] = request.app.state.clock.now_iso()
        items[pos] = merged
        _validate_or_raise(request, items)
        return merged

    try:
        return storage.transact(operation)
    except MutationRejected as exc:
        return _reject(exc.errors)


def _transition(request: Request, item_id: str, expected_version: Any, target: str) -> dict | JSONResponse:
    storage = request.app.state.storage
    allowed = {
        "published": {"draft"},
        "archived": {"published"},
        "draft": {"archived"},
    }

    def operation(items: list[dict]):
        _, current = _find(items, item_id)
        _check_expected_version(current, expected_version)
        if current["status"] not in allowed[target]:
            raise HTTPException(status_code=409, detail=f"transition {current['status']} -> {target} is not allowed")
        now = request.app.state.clock.now_iso()
        changed = copy.deepcopy(current)
        changed["status"] = target
        changed["updated_at"] = now
        changed["version"] += 1
        if target == "published":
            changed["published_at"] = now
        elif target == "draft":
            changed["published_at"] = None
        # archived сохраняет прежний published_at
        index = next(i for i, it in enumerate(items) if it.get("id") == item_id)
        items[index] = changed
        _validate_or_raise(request, items)
        return changed

    try:
        return storage.transact(operation)
    except MutationRejected as exc:
        return _reject(exc.errors)


@router.delete("/api/items/{item_id}", dependencies=[Depends(require_editor)])
def delete_item(request: Request, item_id: str, payload: dict = Body(...)):
    """Удаляет запись только при совпадении ожидаемой версии."""
    expected_version = payload.get("expected_version")

    def operation(items: list[dict]):
        pos, current = _find(items, item_id)
        _check_expected_version(current, expected_version)
        deleted = items.pop(pos)
        return {"ok": True, "id": deleted["id"]}

    return request.app.state.storage.transact(operation)


@router.post("/api/items/{item_id}/publish", dependencies=[Depends(require_editor)])
def publish_item(request: Request, item_id: str, payload: dict = Body(...)):
    return _transition(request, item_id, payload.get("expected_version"), "published")


@router.post("/api/items/{item_id}/archive", dependencies=[Depends(require_editor)])
def archive_item(request: Request, item_id: str, payload: dict = Body(...)):
    return _transition(request, item_id, payload.get("expected_version"), "archived")


@router.post("/api/items/{item_id}/restore", dependencies=[Depends(require_editor)])
def restore_item(request: Request, item_id: str, payload: dict = Body(...)):
    return _transition(request, item_id, payload.get("expected_version"), "draft")


@router.post("/api/import", dependencies=[Depends(require_editor)])
def import_items(request: Request, payload: Any = Body(...)):
    """Проверяет полный документ и атомарно заменяет только контент."""
    if not isinstance(payload, list):
        return _reject([{"index": None, "id": None, "path": "", "code": "ITEM_TYPE"}])
    def operation(items: list[dict]):
        items.clear()
        items.extend(copy.deepcopy(payload))
        _validate_or_raise(request, items)
        return len(items)

    try:
        total = request.app.state.storage.transact(operation)
    except MutationRejected as exc:
        return _reject(exc.errors)
    return {"imported": total, "total": total}
