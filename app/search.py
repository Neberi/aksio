"""Поиск по контракту DATA_CONTRACT.md.

- Нормализация: Unicode lowercase, затем ё → е.
- Токены: непрерывные последовательности L* и Nd; прочие символы — разделители.
- Запись подходит, если содержит каждый уникальный токен запроса (AND).
- Без подстрок, морфологии, ранжирования.
- Пустой запрос — без поискового ограничения (все записи).
"""
from __future__ import annotations

import re

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def normalize(text: str) -> str:
    return (text or "").lower().replace("ё", "е")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(normalize(text))


def _search_text(item: dict) -> str:
    return " ".join(str(item.get(k, "")) for k in ("title", "summary", "body"))


def search(items: list[dict], query: str) -> list[dict]:
    """Записи, содержащие все уникальные токены запроса (AND).

    Порядок не меняется — сортировка выполняется отдельно (см. routes/public.py).
    Пустой запрос — все записи.
    """
    tokens = list(dict.fromkeys(tokenize(query)))
    if not tokens:
        return list(items)
    result = []
    for item in items:
        item_tokens = set(tokenize(_search_text(item)))
        if all(t in item_tokens for t in tokens):
            result.append(item)
    return result