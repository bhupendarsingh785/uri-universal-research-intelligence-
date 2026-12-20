from datetime import datetime, timezone

import pytest

from uri_core.store import SQLiteEvidenceStore


NOW = datetime(2026, 12, 20, tzinfo=timezone.utc)


def store(tmp_path):
    return SQLiteEvidenceStore(tmp_path / "uri.sqlite3")


@pytest.mark.parametrize("http_status", [True, 99, 600, "200"])
def test_attempt_rejects_invalid_http_status(tmp_path, http_status):
    with pytest.raises(ValueError, match="http_status"):
        store(tmp_path).record_research_attempt(
            topic="AI", source_url="https://example.org/a", status="success",
            http_status=http_status, content_type="text/plain", bytes_received=1,
            detail=None, retrieved_at=NOW,
        )


@pytest.mark.parametrize("limit", [True, 0, -1, 101, 1.5])
def test_attempt_search_rejects_invalid_limit(tmp_path, limit):
    with pytest.raises(ValueError, match="limit"):
        store(tmp_path).search_attempts(limit=limit)


@pytest.mark.parametrize("offset", [True, -1, 1.5, "2"])
def test_attempt_search_rejects_invalid_offset(tmp_path, offset):
    with pytest.raises(ValueError, match="offset"):
        store(tmp_path).search_attempts(offset=offset)


def test_attempt_rejects_invalid_optional_field_types(tmp_path):
    with pytest.raises(TypeError, match="content_type"):
        store(tmp_path).record_research_attempt(
            topic="AI", source_url="https://example.org/a", status="success",
            http_status=200, content_type=7, bytes_received=1, detail=None,
            retrieved_at=NOW,
        )


def test_attempt_rejects_naive_or_wrong_timestamp_type(tmp_path):
    target = store(tmp_path)
    with pytest.raises(TypeError, match="datetime"):
        target.record_research_attempt(
            topic="AI", source_url="https://example.org/a", status="success",
            http_status=200, content_type="text/plain", bytes_received=1,
            detail=None, retrieved_at="2026-12-20",
        )
    with pytest.raises(ValueError, match="timezone-aware"):
        target.record_research_attempt(
            topic="AI", source_url="https://example.org/a", status="success",
            http_status=200, content_type="text/plain", bytes_received=1,
            detail=None, retrieved_at=datetime(2026, 12, 20),
        )


def test_store_remains_usable_across_many_closed_connection_cycles(tmp_path):
    target = store(tmp_path)
    for index in range(250):
        target.record_research_attempt(
            topic="AI", source_url=f"https://example.org/{index}", status="blocked",
            http_status=None, content_type=None, bytes_received=0, detail="policy",
            retrieved_at=NOW,
        )
    assert target.attempt_count() == 250
    assert len(target.search_attempts(limit=100)) == 100


def test_in_memory_database_keeps_anchor_alive_with_short_lived_connections():
    target = SQLiteEvidenceStore(":memory:")
    for index in range(5):
        target.record_research_attempt(
            topic="AI", source_url=f"https://example.org/{index}", status="blocked",
            http_status=None, content_type=None, bytes_received=0, detail="policy",
            retrieved_at=NOW,
        )
    assert target.attempt_count() == 5


def test_schema_migration_baseline_is_recorded_once(tmp_path):
    target = store(tmp_path)
    with target._connect() as db:
        versions = [row["version"] for row in db.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        )]
    assert versions == [1, 2, 3]
    # Reopening must be idempotent and must not create duplicate migration rows.
    reopened = SQLiteEvidenceStore(target.database)
    with reopened._connect() as db:
        versions = [row["version"] for row in db.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        )]
    assert versions == [1, 2, 3]


def test_store_rejects_database_from_newer_schema_version(tmp_path):
    target = store(tmp_path)
    with target._connect() as db:
        db.execute("INSERT INTO schema_migrations(version) VALUES (99)")
    with pytest.raises(RuntimeError, match="newer than this URI core supports"):
        SQLiteEvidenceStore(target.database)
