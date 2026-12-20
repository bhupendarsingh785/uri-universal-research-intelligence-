"""SQLite-backed cross-process request pacing for external providers.

Intervals are operator-supplied from each provider's current published policy.
This module does not guess quotas, retry HTTP failures, or rotate credentials.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Callable, Mapping


class SQLiteRateLimiter:
    """Reserve provider request slots atomically across processes sharing a DB.

    Each call reserves a slot under BEGIN IMMEDIATE, commits the reservation,
    then sleeps until that slot. A crash after reservation can waste a slot but
    cannot cause an early request. Use the same database path for all workers.
    """

    def __init__(
        self,
        database: str | Path,
        intervals: Mapping[str, float],
        *,
        clock: Callable[[], float] = time.time,
        sleeper: Callable[[float], None] = time.sleep,
        busy_timeout: float = 10.0,
    ) -> None:
        if not isinstance(intervals, Mapping) or not intervals:
            raise ValueError("intervals must be a non-empty provider-to-seconds mapping")
        validated: dict[str, float] = {}
        for provider, interval in intervals.items():
            if not isinstance(provider, str) or not provider.strip():
                raise ValueError("provider names must be non-empty strings")
            if isinstance(interval, bool) or not isinstance(interval, (int, float)) or interval < 0:
                raise ValueError("provider intervals must be finite non-negative numbers")
            value = float(interval)
            if value == float("inf") or value != value:
                raise ValueError("provider intervals must be finite non-negative numbers")
            validated[provider] = value
        if (
            isinstance(busy_timeout, bool)
            or not isinstance(busy_timeout, (int, float))
            or not 0 < float(busy_timeout) < float("inf")
        ):
            raise ValueError("busy_timeout must be a finite positive number")
        self.database = str(database)
        if self.database == ":memory:":
            raise ValueError("a file-backed SQLite database is required for shared scheduling")
        self.intervals = validated
        self._clock = clock
        self._sleep = sleeper
        self._busy_timeout = float(busy_timeout)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database, timeout=self._busy_timeout)
        connection.execute(f"PRAGMA busy_timeout = {int(self._busy_timeout * 1000)}")
        return connection

    def _initialize(self) -> None:
        if self.database != ":memory:":
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        connection = self._connect()
        try:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS provider_rate_slots (
                    provider TEXT PRIMARY KEY,
                    next_allowed_at REAL NOT NULL
                )
            """)
            connection.commit()
        finally:
            connection.close()

    def wait(self, provider: str) -> None:
        """Wait until this caller's atomically reserved provider slot."""
        if not isinstance(provider, str) or provider not in self.intervals:
            raise ValueError("provider has no configured rate interval")
        now = float(self._clock())
        interval = self.intervals[provider]
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT next_allowed_at FROM provider_rate_slots WHERE provider = ?",
                (provider,),
            ).fetchone()
            slot = max(now, float(row[0]) if row else now)
            connection.execute(
                """INSERT INTO provider_rate_slots(provider, next_allowed_at)
                   VALUES (?, ?)
                   ON CONFLICT(provider) DO UPDATE SET next_allowed_at = excluded.next_allowed_at""",
                (provider, slot + interval),
            )
            connection.commit()
        finally:
            connection.close()
        delay = slot - now
        if delay > 0:
            self._sleep(delay)
