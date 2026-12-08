"""Pydantic-модели ответа. Валидацию входных данных выполняет app.validation."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel


class ContentItem(BaseModel):
    id: str
    kind: Literal["publication", "news", "event"]
    slug: str
    title: str
    summary: str
    body: str
    author: str
    topics: list[str]
    status: Literal["draft", "published", "archived"]
    created_at: str
    updated_at: str
    published_at: Optional[str] = None
    event_start: Optional[str] = None
    event_end: Optional[str] = None
    source_url: Optional[str] = None
    version: int


class ItemSummary(BaseModel):
    id: str
    kind: str
    slug: str
    title: str
    summary: str
    topics: list[str]
    published_at: Optional[str] = None


class ItemDetail(BaseModel):
    """Безопасная публичная проекция карточки материала."""
    id: str
    kind: str
    slug: str
    title: str
    summary: str
    body: str
    author: str
    topics: list[str]
    published_at: Optional[str] = None
    event_start: Optional[str] = None
    event_end: Optional[str] = None
    source_url: str = ""
