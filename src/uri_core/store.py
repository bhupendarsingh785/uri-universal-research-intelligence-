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
            cursor = db.execute(
                """INSERT OR IGNORE INTO evidence_records (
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
            if cursor.rowcount == 1:
                return int(cursor.lastrowid), True
            existing = db.execute(
                "SELECT id FROM evidence_records WHERE normalized_url = ?",
                (record.normalized_url,),
            ).fetchone()
            if existing is None:
                raise RuntimeError("duplicate insert was ignored but original record was not found")
            return int(existing["id"]), False

    def search(
        self,
        query: str = "",
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Search indexed metadata with bounded pagination and optional status filter."""
        if not isinstance(query, str):
            raise TypeError("query must be a string")
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if offset < 0:
            raise ValueError("offset must be non-negative")
        allowed_statuses = {"metadata_only", "full_text", "structured_data"}
        if status is not None and status not in allowed_statuses:
            raise ValueError("unsupported evidence status")
        sql = "SELECT * FROM evidence_records"
        clauses: list[str] = []
        params: list[Any] = []
        if query.strip():
            escaped = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            clauses.append(
                "(title LIKE ? ESCAPE '\\\\' OR publisher LIKE ? ESCAPE '\\\\' "
                "OR author LIKE ? ESCAPE '\\\\' OR source_url LIKE ? ESCAPE '\\\\')"
            )
            params.extend([pattern] * 4)
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY retrieved_at DESC, id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        with self._connect() as db:
            rows = db.execute(sql, params).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json"))
            results.append(item)
        return results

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
