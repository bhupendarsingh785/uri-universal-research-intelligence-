"""SQLite persistence for URI evidence records and research attempts."""

from __future__ import annotations

import json
import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4

from .models import EvidenceRecord, json_compatible


class SQLiteEvidenceStore:
    """Dependency-free store with URL deduplication and append-only attempt history."""

    def __init__(self, database: str | Path) -> None:
        requested_database = str(database)
        self._uri = requested_database == ":memory:"
        self.database = (
            f"file:uri-evidence-{uuid4().hex}?mode=memory&cache=shared"
            if self._uri else requested_database
        )
        self._anchor = sqlite3.connect(self.database, uri=True) if self._uri else None
        if not self._uri:
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a configured connection and always close it after the transaction."""
        connection = sqlite3.connect(self.database, uri=self._uri, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        """Create the baseline schema and record its version transactionally.

        Existing pre-migration databases are adopted as schema version 1 after
        the idempotent baseline tables/indexes are confirmed. Future changes
        must add a new numbered migration rather than editing old migrations.
        """
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            current = db.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
            ).fetchone()["version"]
            if current > 3:
                raise RuntimeError(
                    f"database schema version {current} is newer than this URI core supports (3)"
                )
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
            db.execute("""
                CREATE TABLE IF NOT EXISTS research_attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    status TEXT NOT NULL,
                    http_status INTEGER,
                    content_type TEXT,
                    bytes_received INTEGER NOT NULL CHECK (bytes_received >= 0),
                    detail TEXT,
                    retrieved_at TEXT NOT NULL,
                    evidence_record_id INTEGER REFERENCES evidence_records(id)
                )
            """)
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_attempt_topic_time "
                "ON research_attempts(topic, retrieved_at)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_attempt_url_time "
                "ON research_attempts(source_url, retrieved_at)"
            )
            db.execute(
                "INSERT OR IGNORE INTO schema_migrations(version) VALUES (1)"
            )
            if current < 2:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS evidence_versions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        evidence_record_id INTEGER NOT NULL REFERENCES evidence_records(id),
                        version INTEGER NOT NULL CHECK(version >= 1),
                        content_hash TEXT NOT NULL,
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
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(evidence_record_id, version),
                        UNIQUE(evidence_record_id, content_hash)
                    )
                """)
                db.execute("""
                    CREATE INDEX IF NOT EXISTS idx_evidence_versions_record
                    ON evidence_versions(evidence_record_id, version)
                """)
                legacy_rows = db.execute("SELECT * FROM evidence_records ORDER BY id").fetchall()
                for row in legacy_rows:
                    payload = {
                        "source_url": row["source_url"], "title": row["title"],
                        "publisher": row["publisher"], "author": row["author"],
                        "published_at": row["published_at"], "license_name": row["license_name"],
                        "status": row["status"], "content": row["content"],
                        "metadata_json": row["metadata_json"],
                    }
                    digest = hashlib.sha256(json.dumps(
                        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
                    ).encode("utf-8")).hexdigest()
                    db.execute("""
                        INSERT OR IGNORE INTO evidence_versions(
                            evidence_record_id,version,content_hash,source_url,title,publisher,
                            author,published_at,retrieved_at,license_name,status,content,metadata_json
                        ) VALUES(?,1,?,?,?,?,?,?,?,?,?,?,?)
                    """, (
                        row["id"], digest, row["source_url"], row["title"], row["publisher"],
                        row["author"], row["published_at"], row["retrieved_at"], row["license_name"],
                        row["status"], row["content"], row["metadata_json"],
                    ))
                db.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (2)")
            if current < 3:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS research_claims (
                        claim_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        text TEXT NOT NULL,
                        claim_type TEXT NOT NULL CHECK (
                            claim_type IN ('fact','inference','calculation','hypothesis','recommendation')
                        ),
                        confidence REAL CHECK(confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
                        uncertainty_note TEXT,
                        status TEXT NOT NULL CHECK (
                            status IN ('draft','verified','rejected','conflicted','needs_review')
                        ) DEFAULT 'draft',
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                db.execute("""
                    CREATE TABLE IF NOT EXISTS claim_evidence_links (
                        link_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        claim_id INTEGER NOT NULL REFERENCES research_claims(claim_id),
                        evidence_record_id INTEGER NOT NULL REFERENCES evidence_records(id),
                        evidence_version INTEGER NOT NULL CHECK(evidence_version >= 1),
                        relation TEXT NOT NULL CHECK(relation IN ('supports','contradicts','context')),
                        quote TEXT,
                        start_offset INTEGER,
                        end_offset INTEGER,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        CHECK (
                            (quote IS NULL AND start_offset IS NULL AND end_offset IS NULL)
                            OR (quote IS NOT NULL AND start_offset >= 0 AND end_offset > start_offset)
                        ),
                        UNIQUE(claim_id,evidence_record_id,evidence_version,relation,quote)
                    )
                """)
                db.execute("""
                    CREATE TABLE IF NOT EXISTS claim_verifications (
                        verification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        claim_id INTEGER NOT NULL REFERENCES research_claims(claim_id),
                        verifier TEXT NOT NULL,
                        status TEXT NOT NULL CHECK(status IN ('verified','rejected','needs_review')),
                        rationale TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                db.execute("""
                    CREATE TABLE IF NOT EXISTS claim_conflicts (
                        conflict_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        claim_id INTEGER NOT NULL REFERENCES research_claims(claim_id),
                        other_claim_id INTEGER NOT NULL REFERENCES research_claims(claim_id),
                        relationship TEXT NOT NULL CHECK(relationship IN ('contradicts','related')),
                        rationale TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        CHECK(claim_id != other_claim_id),
                        UNIQUE(claim_id,other_claim_id,relationship)
                    )
                """)
                db.execute("CREATE INDEX IF NOT EXISTS idx_claim_evidence_claim ON claim_evidence_links(claim_id)")
                db.execute("CREATE INDEX IF NOT EXISTS idx_claim_evidence_record ON claim_evidence_links(evidence_record_id,evidence_version)")
                db.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (3)")

    def _insert_evidence(self, db: sqlite3.Connection, record: EvidenceRecord) -> tuple[int, bool]:
        metadata = json.dumps(json_compatible(record.metadata), sort_keys=True, separators=(",", ":"), allow_nan=False)
        cursor = db.execute(
            """INSERT OR IGNORE INTO evidence_records (
                normalized_url, source_url, title, publisher, author,
                published_at, retrieved_at, license_name, status, content, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                record.normalized_url, record.source_url, record.title.strip(),
                record.publisher, record.author,
                record.utc_iso(record.published_at) if record.published_at else None,
                record.utc_iso(record.retrieved_at), record.license_name,
                record.status.value, record.content, metadata,
            ),
        )
        if cursor.rowcount == 1:
            return int(cursor.lastrowid), True
        existing = db.execute(
            "SELECT id FROM evidence_records WHERE normalized_url = ?",
            (record.normalized_url,),
        ).fetchone()
        if existing is None:
            raise RuntimeError("duplicate insert ignored but original record was not found")
        return int(existing["id"]), False

    @staticmethod
    def _version_payload(record: EvidenceRecord) -> dict[str, Any]:
        return {
            "source_url": record.source_url,
            "title": record.title.strip(),
            "publisher": record.publisher,
            "author": record.author,
            "published_at": record.utc_iso(record.published_at) if record.published_at else None,
            "license_name": record.license_name,
            "status": record.status.value,
            "content": record.content,
            "metadata_json": json.dumps(
                json_compatible(record.metadata), sort_keys=True,
                separators=(",", ":"), allow_nan=False,
            ),
        }

    @classmethod
    def _version_hash(cls, record: EvidenceRecord) -> str:
        encoded = json.dumps(
            cls._version_payload(record), sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _append_evidence_version(
        self, db: sqlite3.Connection, record_id: int, record: EvidenceRecord
    ) -> tuple[int, bool]:
        digest = self._version_hash(record)
        existing = db.execute(
            "SELECT version FROM evidence_versions WHERE evidence_record_id=? AND content_hash=?",
            (record_id, digest),
        ).fetchone()
        if existing is not None:
            return int(existing["version"]), False
        latest = db.execute(
            "SELECT COALESCE(MAX(version), 0) AS version FROM evidence_versions WHERE evidence_record_id=?",
            (record_id,),
        ).fetchone()
        version = int(latest["version"]) + 1
        payload = self._version_payload(record)
        db.execute("""
            INSERT INTO evidence_versions(
                evidence_record_id,version,content_hash,source_url,title,publisher,author,
                published_at,retrieved_at,license_name,status,content,metadata_json
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            record_id, version, digest, payload["source_url"], payload["title"],
            payload["publisher"], payload["author"], payload["published_at"],
            record.utc_iso(record.retrieved_at), payload["license_name"], payload["status"],
            payload["content"], payload["metadata_json"],
        ))
        return version, True

    def add_version(self, record: EvidenceRecord) -> dict[str, int | bool]:
        """Append a new evidence revision without overwriting prior snapshots."""
        if not isinstance(record, EvidenceRecord):
            raise TypeError("record must be an EvidenceRecord")
        with self._connect() as db:
            record_id, inserted = self._insert_evidence(db, record)
            version, version_inserted = self._append_evidence_version(db, record_id, record)
        return {
            "record_id": record_id,
            "version": version,
            "record_inserted": inserted,
            "version_inserted": version_inserted,
        }

    def get_versions(self, record_id: int) -> list[dict[str, Any]]:
        if isinstance(record_id, bool) or not isinstance(record_id, int) or record_id < 1:
            raise ValueError("record_id must be a positive integer")
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM evidence_versions WHERE evidence_record_id=? ORDER BY version",
                (record_id,),
            ).fetchall()
        return [{
            "version_id": row["id"],
            "record_id": row["evidence_record_id"],
            "version": row["version"],
            "content_hash": row["content_hash"],
            "source_url": row["source_url"],
            "title": row["title"],
            "publisher": row["publisher"],
            "author": row["author"],
            "published_at": row["published_at"],
            "retrieved_at": row["retrieved_at"],
            "license_name": row["license_name"],
            "status": row["status"],
            "content": row["content"],
            "metadata": json.loads(row["metadata_json"]),
        } for row in rows]

    def add(self, record: EvidenceRecord) -> tuple[int, bool]:
        """Return (record_id, inserted); duplicate URLs never overwrite earlier evidence."""
        with self._connect() as db:
            record_id, inserted = self._insert_evidence(db, record)
            if inserted:
                self._append_evidence_version(db, record_id, record)
            return record_id, inserted

    def record_research_attempt(
        self, *, topic: str, source_url: str, status: str,
        http_status: int | None, content_type: str | None,
        bytes_received: int, detail: str | None, retrieved_at: datetime,
        evidence: EvidenceRecord | None = None,
    ) -> dict[str, int | bool | None]:
        """Atomically persist one attempt and, when supplied, its evidence record."""
        if not isinstance(topic, str) or not topic.strip():
            raise ValueError("topic must be a non-empty string")
        if not isinstance(source_url, str) or not source_url.strip():
            raise ValueError("source_url must be a non-empty string")
        if not isinstance(status, str) or not status.strip():
            raise ValueError("status must be a non-empty string")
        if isinstance(bytes_received, bool) or not isinstance(bytes_received, int) or bytes_received < 0:
            raise ValueError("bytes_received must be a non-negative integer")
        if http_status is not None and (
            isinstance(http_status, bool) or not isinstance(http_status, int)
            or not 100 <= http_status <= 599
        ):
            raise ValueError("http_status must be an integer between 100 and 599 or None")
        for name, value in (("content_type", content_type), ("detail", detail)):
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")
        if not isinstance(retrieved_at, datetime):
            raise TypeError("retrieved_at must be a datetime")
        if retrieved_at.tzinfo is None or retrieved_at.utcoffset() is None:
            raise ValueError("retrieved_at must be timezone-aware")
        if evidence is not None and not isinstance(evidence, EvidenceRecord):
            raise TypeError("evidence must be an EvidenceRecord or None")
        if evidence is not None and evidence.source_url != source_url:
            raise ValueError("evidence source URL must match the attempt URL")
        evidence_id = None
        evidence_inserted = False
        with self._connect() as db:
            if evidence is not None:
                evidence_id, evidence_inserted = self._insert_evidence(db, evidence)
                self._append_evidence_version(db, evidence_id, evidence)
            cursor = db.execute(
                """INSERT INTO research_attempts (
                    topic, source_url, status, http_status, content_type,
                    bytes_received, detail, retrieved_at, evidence_record_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    topic.strip(), source_url, status, http_status, content_type,
                    bytes_received, detail, EvidenceRecord.utc_iso(retrieved_at), evidence_id,
                ),
            )
            attempt_id = int(cursor.lastrowid)
        return {
            "attempt_id": attempt_id,
            "evidence_record_id": evidence_id,
            "evidence_inserted": evidence_inserted,
        }

    def search_attempts(
        self, *, topic: str | None = None, source_url: str | None = None,
        status: str | None = None, limit: int = 50, offset: int = 0,
    ) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        clauses, params = [], []
        for column, value in (("topic", topic), ("source_url", source_url), ("status", status)):
            if value is not None:
                clauses.append(f"{column} = ?")
                params.append(value)
        sql = "SELECT * FROM research_attempts"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY retrieved_at DESC, id DESC LIMIT ? OFFSET ?"
        params.extend((limit, offset))
        with self._connect() as db:
            return [dict(row) for row in db.execute(sql, params).fetchall()]

    def attempt_count(self) -> int:
        with self._connect() as db:
            row = db.execute("SELECT COUNT(*) AS total FROM research_attempts").fetchone()
        return int(row["total"])

    def search(
        self, query: str = "", status: str | None = None, limit: int = 20, offset: int = 0,
    ) -> list[dict[str, Any]]:
        if not isinstance(query, str):
            raise TypeError("query must be a string")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        allowed_statuses = {"metadata_only", "full_text", "structured_data"}
        if status is not None and status not in allowed_statuses:
            raise ValueError("unsupported evidence status")
        sql = "SELECT * FROM evidence_records"
        clauses: list[str] = []
        params: list[Any] = []
        if query.strip():
            escaped = query.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
            pattern = f"%{escaped}%"
            clauses.append(
                "(title LIKE ? ESCAPE '!' OR publisher LIKE ? ESCAPE '!' "
                "OR author LIKE ? ESCAPE '!' OR source_url LIKE ? ESCAPE '!')"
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
