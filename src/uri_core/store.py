"""SQLite persistence for URI evidence records."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from uuid import uuid4
from typing import Any

from .models import EvidenceRecord


class SQLiteEvidenceStore:
    """Small, dependency-free store with URL-level deduplication."""

    def __init__(self, database: str | Path) -> None:
        requested_database = str(database)
        self._uri = requested_database == ":memory:"
        self.database = (
            f"file:uri-evidence-{uuid4().hex}?mode=memory&cache=shared"
            if self._uri
            else requested_database
        )
        self._anchor = sqlite3.connect(self.database, uri=True) if self._uri else None
        if not self._uri:
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database, uri=self._uri, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS evidence_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    normalized_url TEXT NOT NULL UNIQUE,
                    source_url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    publisher TEXT,
                    author TEXT,
                    published_at TEXT,
                    retrieved_at TEXT NOT NULL,
                    license_name TEXT,
                    status TEXT NOT NULL CHECK (
                        status IN ('metadata_only', 'full_text', 'structured_data')
                    ),
                    content TEXT,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_evidence_retrieved "
                "ON evidence_records(retrieved_at)"
            )

    def add(self, record: EvidenceRecord) -> tuple[int, bool]:
        """Return (record_id, inserted); duplicates never overwrite earlier evidence."""
        metadata = json.dumps(record.metadata, sort_keys=True, separators=(",", ":"))
        with self._connect() as db:
            existing = db.execute(
                "SELECT id FROM evidence_records WHERE normalized_url = ?",
                (record.normalized_url,),
            ).fetchone()
            if existing:
                return int(existing["id"]), False
            cursor = db.execute(
                """INSERT INTO evidence_records (
                    normalized_url, source_url, title, publisher, author,
                    published_at, retrieved_at, license_name, status, content, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    record.normalized_url,
                    record.source_url,
                    record.title.strip(),
                    record.publisher,
                    record.author,
                    record.utc_iso(record.published_at) if record.published_at else None,
                    record.utc_iso(record.retrieved_at),
                    record.license_name,
                    record.status.value,
                    record.content,
                    metadata,
                ),
            )
            return int(cursor.lastrowid), True

    def get(self, record_id: int) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM evidence_records WHERE id = ?", (record_id,)
            ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["metadata"] = json.loads(result.pop("metadata_json"))
        return result

    def count(self) -> int:
        with self._connect() as db:
            row = db.execute("SELECT COUNT(*) AS total FROM evidence_records").fetchone()
        return int(row["total"])
