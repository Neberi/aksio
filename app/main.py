"""Точка входа: фабрика приложения FastAPI.

Запуск: uvicorn app.main:create_app --factory --reload
"""
from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path
from datetime import datetime

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .clock import Clock
from .storage import Storage
from .validation import load_schema

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_CONFIG = {
    "app": {
        "data_path": "data/runtime_store.json",
        "seed_path": "data/content_seed.json",
        "schema_path": "data/content_schema.json",
    },
    "auth": {
        "editor_token": "REPLACE_WITH_RANDOM_TOKEN",
        "secret_key": "REPLACE_WITH_RANDOM_SECRET",
        "session_max_age": 3600,
        "cookie_secure": False,
    },
}


def load_config(path: str | None = None) -> dict:
    cfg = {k: dict(v) for k, v in DEFAULT_CONFIG.items()}
    path = path or os.environ.get("AKSIO_CONFIG") or str(ROOT / "config.toml")
    if Path(path).exists():
        with open(path, "rb") as f:
            loaded = tomllib.load(f)
        for section, values in loaded.items():
            cfg.setdefault(section, {}).update(values)
    # Переменные окружения имеют приоритет над файлом конфигурации.
    if os.environ.get("AKSIO_EDITOR_TOKEN"):
        cfg["auth"]["editor_token"] = os.environ["AKSIO_EDITOR_TOKEN"]
    if os.environ.get("AKSIO_SECRET_KEY"):
        cfg["auth"]["secret_key"] = os.environ["AKSIO_SECRET_KEY"]
    if os.environ.get("AKSIO_COOKIE_SECURE"):
        cfg["auth"]["cookie_secure"] = os.environ["AKSIO_COOKIE_SECURE"].lower() in {"1", "true", "yes"}
    return cfg


def _validate_auth_config(cfg: dict) -> None:
    auth = cfg.get("auth", {})
    token = auth.get("editor_token", "")
    secret = auth.get("secret_key", "")
    placeholders = {"change-me", "change-me-too", "dev-secret-change-me", "REPLACE_WITH_RANDOM_TOKEN", "REPLACE_WITH_RANDOM_SECRET"}
    if not isinstance(token, str) or len(token) < 24 or token in placeholders:
        raise RuntimeError("Настройте auth.editor_token: используйте случайный токен длиной не менее 24 символов")
    if not isinstance(secret, str) or len(secret) < 32 or secret in placeholders:
        raise RuntimeError("Настройте auth.secret_key: используйте случайный секрет длиной не менее 32 символов")
    if isinstance(auth.get("session_max_age", 3600), bool) or not isinstance(auth.get("session_max_age", 3600), int) or auth.get("session_max_age", 3600) <= 0:
        raise RuntimeError("auth.session_max_age должен быть положительным целым числом")


def _abs(p: str) -> Path:
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def create_app(config: dict | None = None, clock: Clock | None = None) -> FastAPI:
    from .routes import editor, public

    cfg = config or load_config()
    _validate_auth_config(cfg)
    app = FastAPI(title="Aksio")
    app.state.config = cfg
    app.state.clock = clock or Clock()
    app.state.schema = load_schema(_abs(cfg["app"]["schema_path"]))
    app.state.storage = Storage(_abs(cfg["app"]["data_path"]), _abs(cfg["app"]["seed_path"]))
    app.state.templates = Jinja2Templates(directory=str(ROOT / "app" / "templates"))
    app.state.templates.env.filters["kind_ru"] = lambda value: {
        "publication": "Публикация", "news": "Новость", "event": "Мероприятие"
    }.get(value, value)
    app.state.templates.env.filters["status_ru"] = lambda value: {
        "draft": "Черновик", "published": "Опубликовано", "archived": "В архиве"
    }.get(value, value)
    app.state.templates.env.filters["topic_ru"] = lambda value: {
        "education": "Образование", "history": "История",
        "values": "Ценности", "society": "Общество"
    }.get(value, value)
    def format_datetime_ru(value):
        if not value:
            return "—"
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.strftime("%d.%m.%Y, %H:%M (UTC%z)") if dt.utcoffset() else dt.strftime("%d.%m.%Y, %H:%M")
        except (TypeError, ValueError):
            return value
    app.state.templates.env.filters["datetime_ru"] = format_datetime_ru
    pages_dir = ROOT / "data" / "pages"
    app.state.pages = {
        name: json.loads((pages_dir / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("about", "directions", "contacts")
    }

    app.mount("/static", StaticFiles(directory=str(ROOT / "app" / "static")), name="static")
    app.include_router(public.router)
    app.include_router(editor.router)
    return app

