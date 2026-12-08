"""Вторая реализация поиска — через SQLite FTS5.

Механизм тот же, что в app/search.py (нормализация ё→е, токены L*/Nd, AND),
но выполняется в SQLite. Используется для сравнения производительности
в работе 7 и для доказательства совпадения результата.
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata
from pathlib import Path

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def normalize(text: str) -> str:
    """Unicode lowercase, затем ё → е (как в DATA_CONTRACT.md)."""
    return text.lower().replace("ё", "е")


def tokenize(text: str) -> list[str]:
    """Непрерывные последовательности L* и Nd; прочие символы — разделители."""
    return _TOKEN_RE.findall(normalize(text))


def _search_text(item: dict) -> str:
    return " ".join(str(item.get(k, "")) for k in ("title", "summary", "body"))


class SqlSearchIndex:
    """FTS5-индекс по публичным записям.

    Хранит только id и поисковый текст; сами записи остаются в основном
    хранилище. Индекс пересобирается при replace_all.
    """

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.conn = sqlite3.connect(str(db_path))
        self.conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS content_fts "
            "USING fts5(id UNINDEXED, search_text, tokenize='unicode61')"
        )
        self.conn.commit()

    def rebuild(self, items: list[dict]) -> None:
        self.conn.execute("DELETE FROM content_fts")
        rows = [(item["id"], " ".join(tokenize(_search_text(item)))) for item in items]
        self.conn.executemany(
            "INSERT INTO content_fts(id, search_text) VALUES (?, ?)", rows
        )
        self.conn.commit()

    def search(self, items: list[dict], query: str) -> list[dict]:
        """Возвращает записи, содержащие все уникальные токены запроса (AND)."""
        tokens = list(dict.fromkeys(tokenize(query)))
        if not tokens:
            return list(items)
        # FTS5: каждый токен — отдельный терм, соединённый AND
        fts_query = " AND ".join(f'"{t}"' for t in tokens)
        ids = {
            row[0]
            for row in self.conn.execute(
                "SELECT id FROM content_fts WHERE content_fts MATCH ?", (fts_query,)
            )
        }
        return [item for item in items if item["id"] in ids]

    def close(self) -> None:
        self.conn.close()