"""Источник времени. Подменяется в тестах для детерминизма."""
from __future__ import annotations

from datetime import datetime, timezone


class Clock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)

    def now_iso(self) -> str:
        return self.now().strftime("%Y-%m-%dT%H:%M:%SZ")


class FixedClock(Clock):
    def __init__(self, value: datetime):
        self._value = value

    def now(self) -> datetime:
        return self._value
