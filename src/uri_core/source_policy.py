"""Fail-closed, auditable source permission registry.

Provider-reported license labels are evidence claims, never authorization by themselves.
Only an explicit, unexpired operator review can authorize a narrowly scoped action.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from typing import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4


class SourceAction(StrEnum):
    METADATA = "metadata"
    FULL_TEXT = "full_text"
    DATASET = "dataset"


class ReviewDecision(StrEnum):
    APPROVED = "approved"
    DENIED = "denied"


@dataclass(frozen=True, slots=True)
class SourcePolicyRecord:
    provider: str
    host: str
    terms_url: str
    reviewed_at: datetime
    expires_at: datetime
    reviewed_by: str
    decision: ReviewDecision
    allowed_actions: frozenset[SourceAction]
    permission_basis: str
    provider_license_claim: str | None = None
    attribution_required: bool = True
    notes: str | None = None

    def __post_init__(self) -> None:
        for name in ("provider", "host", "reviewed_by", "permission_basis"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not isinstance(self.decision, ReviewDecision):
            raise TypeError("decision must be a ReviewDecision")
        if not isinstance(self.allowed_actions, (set, frozenset)) or any(
            not isinstance(action, SourceAction) for action in self.allowed_actions
        ):
            raise TypeError("allowed_actions must contain SourceAction values")
        if not isinstance(self.attribution_required, bool):
            raise TypeError("attribution_required must be a bool")
        for name in ("reviewed_at", "expires_at"):
            value = getattr(self, name)
            if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{name} must be timezone-aware")
        if self.expires_at <= self.reviewed_at:
            raise ValueError("expires_at must be later than reviewed_at")
        if not isinstance(self.terms_url, str):
            raise TypeError("terms_url must be a string")
        parsed = urlsplit(self.terms_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("terms_url must be an absolute HTTPS URL without credentials")
        normalized = self.host.strip().lower().rstrip(".")
        try:
            normalized = normalized.encode("idna").decode("ascii")
        except UnicodeError as exc:
            raise ValueError("host must be a valid DNS hostname") from exc
        if not normalized or "/" in normalized or ":" in normalized:
            raise ValueError("host must be a hostname, not a URL or host:port")
        object.__setattr__(self, "host", normalized)
        object.__setattr__(self, "allowed_actions", frozenset(self.allowed_actions))
        for name in ("provider_license_claim", "notes"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")


class SourcePolicyRegistry:
    """SQLite-backed append-only policy history with current revocation state."""

    def __init__(self, database: str | Path) -> None:
        self.database = str(database)
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS source_policy_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    policy_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    event_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_policy_host_time
                    ON source_policy_events(json_extract(payload_json, '$.host'), event_at);
                CREATE TRIGGER IF NOT EXISTS source_policy_events_no_update
                    BEFORE UPDATE ON source_policy_events
                    BEGIN SELECT RAISE(ABORT, 'source policy event history is append-only'); END;
                CREATE TRIGGER IF NOT EXISTS source_policy_events_no_delete
                    BEFORE DELETE ON source_policy_events
                    BEGIN SELECT RAISE(ABORT, 'source policy event history is append-only'); END;
                CREATE TABLE IF NOT EXISTS source_policy_current (
                    policy_id TEXT PRIMARY KEY,
                    host TEXT NOT NULL,
                    active INTEGER NOT NULL CHECK(active IN (0,1)),
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_policy_current_host
                    ON source_policy_current(host, active);
            """)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat()

    @staticmethod
    def _payload(record: SourcePolicyRecord) -> dict:
        return {
            "provider": record.provider.strip(),
            "host": record.host,
            "terms_url": record.terms_url,
            "reviewed_at": SourcePolicyRegistry._iso(record.reviewed_at),
            "expires_at": SourcePolicyRegistry._iso(record.expires_at),
            "reviewed_by": record.reviewed_by.strip(),
            "decision": record.decision.value,
            "allowed_actions": sorted(action.value for action in record.allowed_actions),
            "permission_basis": record.permission_basis.strip(),
            "provider_license_claim": record.provider_license_claim,
            "attribution_required": record.attribution_required,
            "notes": record.notes,
        }

    def add(self, record: SourcePolicyRecord) -> str:
        if not isinstance(record, SourcePolicyRecord):
            raise TypeError("record must be a SourcePolicyRecord")
        policy_id = str(uuid4())
        now = self._iso(datetime.now(timezone.utc))
        payload = json.dumps(self._payload(record), sort_keys=True)
        with self._connect() as db:
            previous = db.execute(
                "SELECT policy_id FROM source_policy_current WHERE host=? AND active=1",
                (record.host,),
            ).fetchall()
            for prior in previous:
                prior_id = prior["policy_id"]
                db.execute(
                    "UPDATE source_policy_current SET active=0 WHERE policy_id=?", (prior_id,)
                )
                db.execute(
                    "INSERT INTO source_policy_events(policy_id,event_type,event_at,payload_json) "
                    "VALUES (?, 'superseded', ?, ?)",
                    (prior_id, now, json.dumps({"superseded_by": policy_id})),
                )
            db.execute(
                "INSERT INTO source_policy_current VALUES (?, ?, 1, ?, ?)",
                (policy_id, record.host, payload, now),
            )
            db.execute(
                "INSERT INTO source_policy_events(policy_id,event_type,event_at,payload_json) "
                "VALUES (?, 'created', ?, ?)", (policy_id, now, payload),
            )
        return policy_id

    def evaluate(self, *, url: str, action: SourceAction, now: datetime | None = None) -> dict:
        if not isinstance(url, str):
            return {"allowed": False, "reason": "invalid_url", "policy_id": None}
        if not isinstance(action, SourceAction):
            raise TypeError("action must be a SourceAction")
        try:
            parsed = urlsplit(url)
            port = parsed.port
        except ValueError:
            return {"allowed": False, "reason": "invalid_or_non_https_url", "policy_id": None}
        if (
            parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or port not in (None, 443) or "\\" in url
            or any(character.isspace() or ord(character) < 0x20 for character in url)
        ):
            return {"allowed": False, "reason": "invalid_or_non_https_url", "policy_id": None}
        try:
            host = parsed.hostname.encode("idna").decode("ascii").lower().rstrip(".")
        except UnicodeError:
            return {"allowed": False, "reason": "invalid_hostname", "policy_id": None}
        current = now or datetime.now(timezone.utc)
        if not isinstance(current, datetime) or current.tzinfo is None or current.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM source_policy_current WHERE host=? AND active=1 ORDER BY created_at DESC",
                (host,),
            ).fetchall()
        for row in rows:
            payload = json.loads(row["payload_json"])
            if payload["decision"] != ReviewDecision.APPROVED.value:
                continue
            if current < datetime.fromisoformat(payload["reviewed_at"]):
                continue
            if current >= datetime.fromisoformat(payload["expires_at"]):
                continue
            if action.value not in payload["allowed_actions"]:
                continue
            return {
                "allowed": True, "reason": "explicit_review_approved",
                "policy_id": row["policy_id"], "provider": payload["provider"],
                "attribution_required": payload["attribution_required"],
                "provider_license_claim": payload["provider_license_claim"],
                "permission_basis": payload["permission_basis"],
            }
        return {"allowed": False, "reason": "no_active_policy_for_host_and_action", "policy_id": None}

    def revoke(self, policy_id: str, *, reason: str, revoked_at: datetime | None = None) -> None:
        if not isinstance(policy_id, str) or not policy_id.strip():
            raise ValueError("policy_id must be a non-empty string")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason must be a non-empty string")
        when = revoked_at or datetime.now(timezone.utc)
        if not isinstance(when, datetime) or when.tzinfo is None or when.utcoffset() is None:
            raise ValueError("revoked_at must be timezone-aware")
        with self._connect() as db:
            row = db.execute(
                "SELECT payload_json FROM source_policy_current WHERE policy_id=? AND active=1",
                (policy_id,),
            ).fetchone()
            if row is None:
                raise KeyError("active policy not found")
            db.execute(
                "UPDATE source_policy_current SET active=0 WHERE policy_id=?", (policy_id,)
            )
            db.execute(
                "INSERT INTO source_policy_events(policy_id,event_type,event_at,payload_json) "
                "VALUES (?, 'revoked', ?, ?)",
                (policy_id, self._iso(when), json.dumps({"reason": reason.strip()})),
            )

    def history(self, policy_id: str) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT event_type,event_at,payload_json FROM source_policy_events "
                "WHERE policy_id=? ORDER BY id", (policy_id,),
            ).fetchall()
        return [
            {"event_type": row["event_type"], "event_at": row["event_at"],
             "payload": json.loads(row["payload_json"])}
            for row in rows
        ]
