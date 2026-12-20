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

    CURRENT_SCHEMA_VERSION = 5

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
            if version < 3:
                db.executescript("""
                    CREATE TABLE agent_task_runs (
                        task_run_id TEXT PRIMARY KEY,
                        run_id TEXT NOT NULL,
                        task_id TEXT,
                        idempotency_key TEXT UNIQUE,
                        agent_id TEXT,
                        goal TEXT NOT NULL,
                        capability TEXT NOT NULL,
                        action_class TEXT NOT NULL,
                        dependencies_json TEXT NOT NULL,
                        state TEXT NOT NULL CHECK(state IN (
                            'pending','running','succeeded','failed','blocked','cancelled','interrupted'
                        )),
                        attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count >= 0),
                        max_attempts INTEGER NOT NULL CHECK(max_attempts > 0),
                        output_json TEXT,
                        error TEXT,
                        cancellation_requested INTEGER NOT NULL DEFAULT 0 CHECK(cancellation_requested IN (0,1)),
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        started_at TEXT,
                        finished_at TEXT,
                        FOREIGN KEY(agent_id) REFERENCES agents(agent_id)
                    );
                    CREATE INDEX idx_agent_task_runs_run ON agent_task_runs(run_id, created_at, task_run_id);
                    CREATE INDEX idx_agent_task_runs_state ON agent_task_runs(state, updated_at);
                    INSERT INTO agent_schema_migrations(version) VALUES (3);
                """)
                version = 3
            if version < 4:
                db.execute("ALTER TABLE agent_task_runs ADD COLUMN context_json TEXT NOT NULL DEFAULT '[]'")
                db.execute("INSERT INTO agent_schema_migrations(version) VALUES (4)")
                version = 4
            if version < 5:
                db.executescript("""
                    ALTER TABLE agent_task_runs ADD COLUMN lease_owner TEXT;
                    ALTER TABLE agent_task_runs ADD COLUMN lease_expires_at TEXT;
                    ALTER TABLE agent_task_runs ADD COLUMN heartbeat_at TEXT;
                    ALTER TABLE agent_task_runs ADD COLUMN fencing_token INTEGER NOT NULL DEFAULT 0;
                    ALTER TABLE agent_task_runs ADD COLUMN next_attempt_at TEXT;
                    ALTER TABLE agent_task_runs ADD COLUMN last_error_class TEXT;
                    CREATE INDEX idx_agent_task_runs_queue
                        ON agent_task_runs(state, next_attempt_at, created_at);
                    CREATE INDEX idx_agent_task_runs_lease
                        ON agent_task_runs(state, lease_expires_at);
                    INSERT INTO agent_schema_migrations(version) VALUES (5);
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
            if success:
                cursor = db.execute(
                    "UPDATE agents SET completed_tasks=completed_tasks+1, updated_at=CURRENT_TIMESTAMP WHERE agent_id=?",
                    (agent_id,))
            else:
                cursor = db.execute(
                    "UPDATE agents SET failed_tasks=failed_tasks+1, updated_at=CURRENT_TIMESTAMP WHERE agent_id=?",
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
        if not isinstance(include_untrusted, bool):
            raise TypeError("include_untrusted must be a boolean")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer between 1 and 1000")
        now = datetime.now(timezone.utc).isoformat()
        sql = """SELECT m.* FROM agent_memory m
            WHERE m.namespace=?
            AND ((? IS NULL AND m.owner_agent_id IS NULL) OR
                 (? IS NOT NULL AND (m.owner_agent_id=? OR (
                    m.owner_agent_id IS NULL AND NOT EXISTS (
                        SELECT 1 FROM agent_memory own
                        WHERE own.owner_agent_id=? AND own.namespace=m.namespace
                        AND own.memory_key=m.memory_key
                    )))))
            AND m.memory_id=(SELECT MAX(v.memory_id) FROM agent_memory v
                WHERE v.namespace=m.namespace AND v.memory_key=m.memory_key
                AND v.owner_agent_id IS m.owner_agent_id)
            AND (m.expires_at IS NULL OR m.expires_at>?)
            AND m.is_tombstone=0
            AND (?=1 OR m.trust_level != 'untrusted')
            AND (? IS NULL OR m.memory_key=?)
            ORDER BY m.memory_id DESC LIMIT ?"""
        params = (namespace.strip(), owner_agent_id, owner_agent_id, owner_agent_id,
                  owner_agent_id, now, int(include_untrusted),
                  key.strip() if key is not None else None,
                  key.strip() if key is not None else None, limit)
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



    @staticmethod
    def _task_run_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "task_run_id": row["task_run_id"], "run_id": row["run_id"],
            "task_id": row["task_id"], "idempotency_key": row["idempotency_key"],
            "agent_id": row["agent_id"], "goal": row["goal"],
            "capability": row["capability"], "action_class": row["action_class"],
            "dependencies": tuple(json.loads(row["dependencies_json"])),
            "context": tuple(tuple(pair) for pair in json.loads(row["context_json"])),
            "state": row["state"], "attempt_count": row["attempt_count"],
            "max_attempts": row["max_attempts"],
            "output": json.loads(row["output_json"]) if row["output_json"] is not None else None,
            "error": row["error"], "cancellation_requested": bool(row["cancellation_requested"]),
            "created_at": row["created_at"], "updated_at": row["updated_at"],
            "started_at": row["started_at"], "finished_at": row["finished_at"],
        }

    @staticmethod
    def _task_json(value: Any, field: str, limit: int = 262144) -> str:
        try:
            encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{field} must be finite JSON data") from exc
        if len(encoded.encode("utf-8")) > limit:
            raise ValueError(f"{field} exceeds {limit} bytes")
        return encoded

    def create_task_run(self, *, run_id: str, goal: str, capability: str,
                        action_class: str, task_id: str | None = None,
                        dependencies: tuple[str, ...] = (), context: tuple[tuple[str, str], ...] = (),
                        agent_id: str | None = None, idempotency_key: str | None = None,
                        max_attempts: int = 1) -> dict[str, Any]:
        """Persist a pending task before execution; reuse only exact idempotent requests."""
        for name, value, maximum in (("run_id", run_id, 200), ("goal", goal, 12000),
                                     ("capability", capability, 300), ("action_class", action_class, 80)):
            if not isinstance(value, str) or not value.strip() or len(value) > maximum:
                raise ValueError(f"{name} must be a non-empty string of at most {maximum} characters")
        if task_id is not None and (not isinstance(task_id, str) or not task_id.strip() or len(task_id) > 200):
            raise ValueError("task_id must be a non-empty string of at most 200 characters or None")
        if idempotency_key is not None and (not isinstance(idempotency_key, str)
                or not idempotency_key.strip() or len(idempotency_key) > 200):
            raise ValueError("idempotency_key must be a non-empty string of at most 200 characters or None")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 20:
            raise ValueError("max_attempts must be an integer between 1 and 20")
        if not isinstance(dependencies, tuple) or any(not isinstance(x, str) or not x.strip() for x in dependencies):
            raise ValueError("dependencies must be a tuple of non-empty task IDs")
        if not isinstance(context, tuple) or any(
            not isinstance(pair, tuple) or len(pair) != 2
            or not all(isinstance(part, str) for part in pair)
            for pair in context
        ):
            raise ValueError("context must be a tuple of string key/value pairs")
        if len({pair[0] for pair in context}) != len(context) or any(not pair[0] for pair in context):
            raise ValueError("context keys must be non-empty and unique")
        deps = self._task_json(list(dict.fromkeys(dependencies)), "dependencies", 16000)
        context_json = self._task_json(list(context), "context", 64000)
        task_run_id = str(uuid4())
        with self._connect() as db:
            if agent_id is not None and db.execute("SELECT 1 FROM agents WHERE agent_id=?", (agent_id,)).fetchone() is None:
                raise KeyError(f"unknown task agent: {agent_id}")
            if idempotency_key is not None:
                old = db.execute("SELECT * FROM agent_task_runs WHERE idempotency_key=?", (idempotency_key,)).fetchone()
                if old is not None:
                    same = (old["run_id"] == run_id.strip() and old["goal"] == goal.strip()
                            and old["capability"] == capability.strip() and old["action_class"] == action_class.strip()
                            and old["dependencies_json"] == deps and old["agent_id"] == agent_id and old["task_id"] == task_id
                            and old["max_attempts"] == max_attempts
                            and old["context_json"] == context_json)
                    if not same:
                        raise ValueError("idempotency_key was already used for a different task")
                    return self._task_run_dict(old)
            db.execute("""INSERT INTO agent_task_runs(task_run_id,run_id,task_id,idempotency_key,agent_id,
                goal,capability,action_class,dependencies_json,state,max_attempts,context_json)
                VALUES(?,?,?,?,?,?,?,?,?, 'pending',?,?)""",
                (task_run_id,run_id.strip(),task_id,idempotency_key,agent_id,goal.strip(),capability.strip(),
                 action_class.strip(),deps,max_attempts,context_json))
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES('task_run_created',?,?,?)""",
                (agent_id,goal.strip(),json.dumps({"task_run_id":task_run_id,"run_id":run_id.strip()})))
            row = db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?", (task_run_id,)).fetchone()
        return self._task_run_dict(row)

    def get_task_run(self, task_run_id: str) -> dict[str, Any]:
        if not isinstance(task_run_id, str) or not task_run_id.strip():
            raise ValueError("task_run_id must be a non-empty string")
        with self._connect() as db:
            row = db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?", (task_run_id,)).fetchone()
        if row is None:
            raise KeyError(f"unknown task run: {task_run_id}")
        return self._task_run_dict(row)

    def list_task_runs(self, *, run_id: str | None = None, state: str | None = None,
                       limit: int = 100) -> tuple[dict[str, Any], ...]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer between 1 and 1000")
        if run_id is not None and (not isinstance(run_id, str) or not run_id.strip()):
            raise ValueError("run_id must be a non-empty string or None")
        allowed = {"pending","running","succeeded","failed","blocked","cancelled","interrupted"}
        if state is not None and state not in allowed:
            raise ValueError("unsupported task state")
        params = (run_id, run_id, state, state, limit)
        with self._connect() as db:
            rows = db.execute("""SELECT * FROM agent_task_runs
                WHERE (? IS NULL OR run_id=?) AND (? IS NULL OR state=?)
                ORDER BY created_at,task_run_id LIMIT ?""", params).fetchall()
        return tuple(self._task_run_dict(row) for row in rows)

    def transition_task_run(self, task_run_id: str, *, state: str, expected_state: str,
                            agent_id: str | None = None, output: Any = None,
                            error: str | None = None) -> dict[str, Any]:
        transitions = {"pending":{"running","failed","blocked","cancelled"},
            "running":{"succeeded","failed","cancelled","interrupted"},
            "interrupted":{"pending","cancelled"},"failed":{"pending","cancelled"},
            "blocked":{"pending","cancelled"},"succeeded":set(),"cancelled":set()}
        if expected_state not in transitions or state not in transitions[expected_state]:
            raise ValueError("invalid task state transition")
        if error is not None and (not isinstance(error,str) or len(error)>12000):
            raise ValueError("error must be a string of at most 12000 characters or None")
        encoded = None if output is None else self._task_json(output,"output")
        with self._connect() as db:
            row = db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?", (task_run_id,)).fetchone()
            if row is None: raise KeyError(f"unknown task run: {task_run_id}")
            if row["state"] != expected_state:
                raise RuntimeError(f"task state changed concurrently: expected {expected_state}, found {row['state']}")
            if state == "running" and row["attempt_count"] >= row["max_attempts"]:
                raise RuntimeError("task retry limit exhausted")
            if agent_id is not None and db.execute("SELECT 1 FROM agents WHERE agent_id=?", (agent_id,)).fetchone() is None:
                raise KeyError(f"unknown task agent: {agent_id}")
            inc = 1 if state == "running" else 0
            started = state == "running"
            finished = state in {"succeeded","failed","blocked","cancelled"}
            cur = db.execute("""UPDATE agent_task_runs SET state=?,agent_id=COALESCE(?,agent_id),
                attempt_count=attempt_count+?,output_json=?,error=?,updated_at=CURRENT_TIMESTAMP,
                started_at=CASE WHEN ? THEN COALESCE(started_at,CURRENT_TIMESTAMP) ELSE started_at END,
                finished_at=CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE finished_at END
                WHERE task_run_id=? AND state=?""",
                (state,agent_id,inc,encoded,error,started,finished,task_run_id,expected_state))
            if cur.rowcount != 1: raise RuntimeError("task state transition lost a concurrency race")
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES(?,?,?,?)""",("task_run_"+state,agent_id or row["agent_id"],row["goal"],
                json.dumps({"task_run_id":task_run_id,"attempt":row["attempt_count"]+inc})))
            updated = db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?", (task_run_id,)).fetchone()
        return self._task_run_dict(updated)

    def request_task_cancellation(self, task_run_id: str) -> dict[str, Any]:
        with self._connect() as db:
            cur = db.execute("""UPDATE agent_task_runs SET cancellation_requested=1,
                state=CASE WHEN state='pending' THEN 'cancelled' ELSE state END,
                finished_at=CASE WHEN state='pending' THEN CURRENT_TIMESTAMP ELSE finished_at END,
                updated_at=CURRENT_TIMESTAMP WHERE task_run_id=? AND state IN ('pending','running')""",
                (task_run_id,))
            if cur.rowcount != 1:
                raise RuntimeError("task is not pending or running, or cancellation was already requested")
            row = db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?", (task_run_id,)).fetchone()
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES('task_cancellation_requested',?,?,?)""",
                (row["agent_id"],row["goal"],json.dumps({"task_run_id":task_run_id})))
        return self._task_run_dict(row)

    def recover_interrupted_task_runs(self) -> int:
        """Mark crash-left running tasks interrupted; never replay them automatically."""
        with self._connect() as db:
            rows = db.execute("SELECT task_run_id,agent_id,goal FROM agent_task_runs WHERE state='running'").fetchall()
            db.execute("""UPDATE agent_task_runs SET state='interrupted',
                error='process ended before completion; explicit recovery decision required',
                updated_at=CURRENT_TIMESTAMP WHERE state='running'""")
            for row in rows:
                db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                    VALUES('task_run_interrupted',?,?,?)""",
                    (row["agent_id"],row["goal"],json.dumps({"task_run_id":row["task_run_id"]})))
        return len(rows)

    def resume_task_run(self, task_run_id: str) -> dict[str, Any]:
        current = self.get_task_run(task_run_id)
        if current["action_class"] in {"modify_system","external_side_effect","destructive"}:
            raise PermissionError("system-modifying, external-side-effect, or destructive tasks cannot be automatically resumed")
        if current["attempt_count"] >= current["max_attempts"]:
            raise RuntimeError("task retry limit exhausted")
        return self.transition_task_run(task_run_id,state="pending",expected_state=current["state"],
            error="explicitly requeued; executor must independently establish idempotency")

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
