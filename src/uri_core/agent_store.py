"""Durable SQLite persistence for URI agents, task outcomes and audit events."""
from __future__ import annotations

import json
import os
import tempfile
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Iterator
from uuid import uuid4


class SQLiteAgentStore:
    """Versioned durable agent metadata store; executable code is never persisted."""

    CURRENT_SCHEMA_VERSION = 2

    def __init__(self, database: str | Path) -> None:
        requested = str(database)
        self._memory = requested == ":memory:"
        self.database = (
            f"file:uri-agents-{uuid4().hex}?mode=memory&cache=shared"
            if self._memory else requested
        )
        self._anchor = sqlite3.connect(self.database, uri=True) if self._memory else None
        if not self._memory:
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.database, uri=self._memory, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS agent_schema_migrations (
                version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            row = db.execute("SELECT MAX(version) AS version FROM agent_schema_migrations").fetchone()
            version = row["version"] or 0
            if version > self.CURRENT_SCHEMA_VERSION:
                raise RuntimeError("agent database schema is newer than this URI version")
            if version < 1:
                db.executescript("""
                    CREATE TABLE agents (
                        agent_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                        purpose TEXT NOT NULL,
                        capabilities_json TEXT NOT NULL,
                        version TEXT NOT NULL,
                        tools_json TEXT NOT NULL,
                        max_concurrent_tasks INTEGER NOT NULL CHECK(max_concurrent_tasks > 0),
                        state TEXT NOT NULL CHECK(state IN ('ready','running','disabled','failed')),
                        completed_tasks INTEGER NOT NULL DEFAULT 0 CHECK(completed_tasks >= 0),
                        failed_tasks INTEGER NOT NULL DEFAULT 0 CHECK(failed_tasks >= 0),
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE TABLE agent_events (
                        event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        event_type TEXT NOT NULL,
                        agent_id TEXT,
                        task_goal TEXT,
                        details_json TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY(agent_id) REFERENCES agents(agent_id)
                    );
                    CREATE INDEX idx_agent_events_agent_time
                        ON agent_events(agent_id, event_id);
                    INSERT INTO agent_schema_migrations(version) VALUES (1);
                """)
                version = 1
            if version < 2:
                db.executescript("""
                    CREATE TABLE agent_memory (
                        memory_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        owner_agent_id TEXT,
                        namespace TEXT NOT NULL,
                        memory_key TEXT NOT NULL,
                        value_json TEXT NOT NULL,
                        source TEXT NOT NULL,
                        trust_level TEXT NOT NULL CHECK(
                            trust_level IN ('untrusted','observed','verified','user_approved')
                        ),
                        expires_at TEXT,
                        is_tombstone INTEGER NOT NULL DEFAULT 0 CHECK(is_tombstone IN (0,1)),
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY(owner_agent_id) REFERENCES agents(agent_id)
                    );
                    CREATE INDEX idx_agent_memory_lookup
                        ON agent_memory(owner_agent_id, namespace, memory_key, memory_id);
                    INSERT INTO agent_schema_migrations(version) VALUES (2);
                """)
            db.commit()

    @staticmethod
    def _spec_payload(spec) -> tuple[str, str, str, str, str, int]:
        return (
            spec.name, spec.purpose,
            json.dumps(spec.capabilities, ensure_ascii=False, allow_nan=False),
            spec.version,
            json.dumps(spec.tools, ensure_ascii=False, allow_nan=False),
            spec.max_concurrent_tasks,
        )

    def save_agent(self, agent_id: str, spec, state: str = "disabled") -> None:
        name, purpose, capabilities, version, tools, concurrency = self._spec_payload(spec)
        with self._connect() as db:
            db.execute("""INSERT INTO agents(
                agent_id,name,purpose,capabilities_json,version,tools_json,
                max_concurrent_tasks,state
            ) VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(agent_id) DO UPDATE SET
                name=excluded.name,purpose=excluded.purpose,
                capabilities_json=excluded.capabilities_json,version=excluded.version,
                tools_json=excluded.tools_json,
                max_concurrent_tasks=excluded.max_concurrent_tasks,
                updated_at=CURRENT_TIMESTAMP""",
                (agent_id,name,purpose,capabilities,version,tools,concurrency,state))

    def list_agents(self) -> tuple[dict[str, Any], ...]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM agents ORDER BY created_at, agent_id").fetchall()
        return tuple({
            "agent_id": row["agent_id"],
            "name": row["name"],
            "purpose": row["purpose"],
            "capabilities": tuple(json.loads(row["capabilities_json"])),
            "version": row["version"],
            "tools": tuple(json.loads(row["tools_json"])),
            "max_concurrent_tasks": row["max_concurrent_tasks"],
            "state": row["state"],
            "completed_tasks": row["completed_tasks"],
            "failed_tasks": row["failed_tasks"],
        } for row in rows)

    def update_state(self, agent_id: str, state: str) -> None:
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE agents SET state=?, updated_at=CURRENT_TIMESTAMP WHERE agent_id=?",
                (state, agent_id))
            if cursor.rowcount != 1:
                raise KeyError(f"unknown persisted agent: {agent_id}")

    def record_task(self, agent_id: str, *, success: bool, task_goal: str, error: str | None = None) -> None:
        with self._connect() as db:
            column = "completed_tasks" if success else "failed_tasks"
            cursor = db.execute(
                f"UPDATE agents SET {column}={column}+1, updated_at=CURRENT_TIMESTAMP WHERE agent_id=?",
                (agent_id,))
            if cursor.rowcount != 1:
                raise KeyError(f"unknown persisted agent: {agent_id}")
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES(?,?,?,?)""",
                ("task_succeeded" if success else "task_failed", agent_id, task_goal,
                 json.dumps({"error": error}, ensure_ascii=False, allow_nan=False)))

    def append_event(self, event_type: str, *, agent_id: str | None = None,
                     task_goal: str | None = None, details: dict[str, Any] | None = None) -> None:
        payload = {} if details is None else details
        encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, sort_keys=True)
        with self._connect() as db:
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES(?,?,?,?)""", (event_type, agent_id, task_goal, encoded))

    def events(self, agent_id: str | None = None, limit: int = 100) -> tuple[dict[str, Any], ...]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer between 1 and 1000")
        with self._connect() as db:
            if agent_id is None:
                rows = db.execute(
                    "SELECT * FROM agent_events ORDER BY event_id DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM agent_events WHERE agent_id=? ORDER BY event_id DESC LIMIT ?",
                    (agent_id, limit)).fetchall()
        return tuple({
            "event_id": row["event_id"], "event_type": row["event_type"],
            "agent_id": row["agent_id"], "task_goal": row["task_goal"],
            "details": json.loads(row["details_json"]), "created_at": row["created_at"],
        } for row in rows)


    def remember(
        self, *, owner_agent_id: str | None, namespace: str, key: str, value: Any,
        source: str, trust_level: str = "untrusted", expires_at: datetime | None = None,
    ) -> int:
        """Append a versioned memory fact; prior versions are never overwritten."""
        for name, item in (("namespace", namespace), ("key", key), ("source", source)):
            if not isinstance(item, str) or not item.strip() or len(item) > 200:
                raise ValueError(f"{name} must be a non-empty string of at most 200 characters")
        if trust_level not in {"untrusted", "observed", "verified", "user_approved"}:
            raise ValueError("unsupported memory trust level")
        if expires_at is not None:
            if not isinstance(expires_at, datetime) or expires_at.tzinfo is None or expires_at.utcoffset() is None:
                raise ValueError("expires_at must be a timezone-aware datetime or None")
            expires_text = expires_at.astimezone(timezone.utc).isoformat()
        else:
            expires_text = None
        try:
            encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)
        except (TypeError, ValueError) as exc:
            raise ValueError("memory value must be finite JSON data") from exc
        if len(encoded.encode("utf-8")) > 65536:
            raise ValueError("memory value exceeds 64 KiB")
        with self._connect() as db:
            if owner_agent_id is not None and db.execute(
                "SELECT 1 FROM agents WHERE agent_id=?", (owner_agent_id,)
            ).fetchone() is None:
                raise KeyError(f"unknown memory owner agent: {owner_agent_id}")
            cursor = db.execute("""INSERT INTO agent_memory(
                owner_agent_id,namespace,memory_key,value_json,source,trust_level,expires_at
            ) VALUES(?,?,?,?,?,?,?)""", (
                owner_agent_id, namespace.strip(), key.strip(), encoded, source.strip(),
                trust_level, expires_text,
            ))
            memory_id = int(cursor.lastrowid)
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES(?,?,?,?)""", (
                "memory_written", owner_agent_id, key.strip(),
                json.dumps({"namespace": namespace.strip(), "trust_level": trust_level,
                            "source": source.strip(), "memory_id": memory_id}),
            ))
        return memory_id

    def recall(
        self, *, owner_agent_id: str | None, namespace: str, key: str | None = None,
        include_untrusted: bool = False, limit: int = 100,
    ) -> tuple[dict[str, Any], ...]:
        """Recall latest non-expired facts in this agent's scope plus global facts."""
        if owner_agent_id is not None and (
            not isinstance(owner_agent_id, str) or not owner_agent_id.strip()
        ):
            raise ValueError("owner_agent_id must be a non-empty string or None")
        if not isinstance(namespace, str) or not namespace.strip():
            raise ValueError("namespace must be a non-empty string")
        if key is not None and (not isinstance(key, str) or not key.strip()):
            raise ValueError("key must be a non-empty string or None")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer between 1 and 1000")
        now = datetime.now(timezone.utc).isoformat()
        trust_clause = "" if include_untrusted else "AND m.trust_level != 'untrusted'"
        key_clause = "AND m.memory_key=?" if key is not None else ""
        if owner_agent_id is None:
            scope_clause = "m.owner_agent_id IS NULL"
            params: list[Any] = [namespace.strip(), now]
        else:
            scope_clause = """(m.owner_agent_id=? OR (
                m.owner_agent_id IS NULL AND NOT EXISTS (
                    SELECT 1 FROM agent_memory own
                    WHERE own.owner_agent_id=? AND own.namespace=m.namespace
                    AND own.memory_key=m.memory_key
                )) )"""
            params = [namespace.strip(), owner_agent_id, owner_agent_id, now]
        if key is not None:
            params.append(key.strip())
        params.append(limit)
        sql = f"""SELECT m.* FROM agent_memory m
            WHERE m.namespace=? AND {scope_clause}
            AND m.memory_id=(SELECT MAX(v.memory_id) FROM agent_memory v
                WHERE v.namespace=m.namespace AND v.memory_key=m.memory_key
                AND v.owner_agent_id IS m.owner_agent_id)
            AND (m.expires_at IS NULL OR m.expires_at>?)
            AND m.is_tombstone=0 {trust_clause} {key_clause}
            ORDER BY m.memory_id DESC LIMIT ?"""
        with self._connect() as db:
            rows = db.execute(sql, params).fetchall()
        return tuple({
            "memory_id": row["memory_id"], "owner_agent_id": row["owner_agent_id"],
            "namespace": row["namespace"], "key": row["memory_key"],
            "value": json.loads(row["value_json"]), "source": row["source"],
            "trust_level": row["trust_level"], "expires_at": row["expires_at"],
        } for row in rows)

    def forget(self, *, owner_agent_id: str | None, namespace: str, key: str,
               source: str = "user_request") -> int:
        """Append a tombstone; retain prior versions for audit and correction."""
        if not isinstance(namespace, str) or not namespace.strip():
            raise ValueError("namespace must be a non-empty string")
        if not isinstance(key, str) or not key.strip():
            raise ValueError("key must be a non-empty string")
        if not isinstance(source, str) or not source.strip():
            raise ValueError("source must be a non-empty string")
        with self._connect() as db:
            if owner_agent_id is not None and db.execute(
                "SELECT 1 FROM agents WHERE agent_id=?", (owner_agent_id,)
            ).fetchone() is None:
                raise KeyError(f"unknown memory owner agent: {owner_agent_id}")
            cursor = db.execute("""INSERT INTO agent_memory(
                owner_agent_id,namespace,memory_key,value_json,source,trust_level,is_tombstone
            ) VALUES(?,?,?,?,?,'user_approved',1)""", (
                owner_agent_id, namespace.strip(), key.strip(), "null", source.strip(),
            ))
            memory_id = int(cursor.lastrowid)
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES('memory_forgotten',?,?,?)""", (
                owner_agent_id, key.strip(),
                json.dumps({"namespace": namespace.strip(), "memory_id": memory_id}),
            ))
        return memory_id


    def verify_integrity(self) -> bool:
        with self._connect() as db:
            row = db.execute("PRAGMA integrity_check").fetchone()
        return bool(row and row[0] == "ok")

    def backup_to(self, destination: str | Path) -> Path:
        """Create an atomic SQLite backup and verify it before publishing the file."""
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
        )
        os.close(fd)
        temporary = Path(temporary_name)
        try:
            with self._connect() as source:
                backup = sqlite3.connect(str(temporary), timeout=10)
                try:
                    source.backup(backup)
                    check = backup.execute("PRAGMA integrity_check").fetchone()
                    if not check or check[0] != "ok":
                        raise RuntimeError("agent database backup failed integrity_check")
                    backup.commit()
                finally:
                    backup.close()
            os.replace(temporary, target)
            return target
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
