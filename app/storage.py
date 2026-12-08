"""Файловое хранилище ContentItem с атомарной записью и блокировкой процесса."""
from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Callable, TypeVar

T = TypeVar("T")


class Storage:
    """JSON-хранилище.

    Блокировка защищает последовательности чтение/изменение/запись внутри одного
    процесса. Для нескольких worker-процессов следует использовать SQLite или
    отдельную межпроцессную блокировку.
    """

    def __init__(self, path: Path, seed_path: Path | None = None):
        self.path = Path(path)
        self._lock = threading.RLock()
        if not self.path.exists() and seed_path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write(json.loads(Path(seed_path).read_text(encoding="utf-8")))
        self._items: list[dict] = self._read()

    def _read(self) -> list[dict]:
        if not self.path.exists():
            return []
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("Хранилище должно содержать JSON-массив")
        return data

    def _write(self, items: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(items, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def all(self) -> list[dict]:
        with self._lock:
            return copy.deepcopy(self._items)

    def get_by_id(self, item_id: str) -> dict | None:
        return next((i for i in self.all() if i.get("id") == item_id), None)

    def get_by_slug(self, slug: str) -> dict | None:
        return next((i for i in self.all() if i.get("slug") == slug), None)

    def replace_all(self, items: list[dict]) -> None:
        """Атомарно заменяет весь набор контента."""
        with self._lock:
            candidate = copy.deepcopy(items)
            self._write(candidate)
            self._items = candidate

    def transact(self, operation: Callable[[list[dict]], T]) -> T:
        """Выполняет read-modify-write в одной критической секции.

        Если operation выбрасывает исключение, изменения не сохраняются.
        """
        with self._lock:
            candidate = copy.deepcopy(self._items)
            result = operation(candidate)
            self._write(candidate)
            self._items = candidate
            return copy.deepcopy(result)
