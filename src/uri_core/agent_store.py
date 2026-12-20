"""Durable SQLite persistence for URI agents, task outcomes and audit events."""
from __future__ import annotations

import json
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
            db.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            row = db.execute("SELECT MAX(version) AS version FROM schema_migrations").fetchone()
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
                    INSERT INTO schema_migrations(version) VALUES (1);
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
                    INSERT INTO schema_migrations(version) VALUES (2);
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
