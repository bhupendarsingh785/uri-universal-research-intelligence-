from datetime import datetime, timezone

import pytest

from uri_core import EvidenceRecord, EvidenceStatus, EvidenceRegistry


NOW = datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc)


def record(**overrides):
    values = {
        "source_url": "https://Example.org/paper?id=7#section",
        "title": "A research paper",
        "retrieved_at": NOW,
        "publisher": "Example Institute",
        "status": EvidenceStatus.METADATA_ONLY,
        "metadata": {"source_kind": "primary"},
    }
    values.update(overrides)
    return EvidenceRecord(**values)


def test_ingest_and_read_back(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    result = registry.ingest(record())
    saved = registry.get(result["record_id"])

    assert result["inserted"] is True
    assert saved["title"] == "A research paper"
    assert saved["normalized_url"] == "https://example.org/paper?id=7"
    assert saved["metadata"] == {"source_kind": "primary"}
    assert saved["status"] == "metadata_only"
    assert registry.count() == 1


def test_duplicate_url_does_not_overwrite_original(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    first = registry.ingest(record())
    second = registry.ingest(record(title="Changed title", source_url="https://example.org/paper?id=7"))

    assert first == {"record_id": second["record_id"], "inserted": True}
    assert second["inserted"] is False
    assert registry.get(first["record_id"])["title"] == "A research paper"
    assert registry.count() == 1


@pytest.mark.parametrize("url", ["", "ftp://example.org/file", "/relative/path"])
def test_rejects_invalid_source_url(url):
    with pytest.raises(ValueError, match="absolute HTTP"):
        record(source_url=url)


def test_rejects_naive_retrieval_timestamp():
    with pytest.raises(ValueError, match="timezone-aware"):
        record(retrieved_at=datetime(2026, 12, 20))


def test_full_text_requires_content():
    with pytest.raises(ValueError, match="non-empty content"):
        record(status=EvidenceStatus.FULL_TEXT)


def test_metadata_record_cannot_silently_store_content():
    with pytest.raises(ValueError, match="only allowed"):
        record(content="unlabelled text")


def test_credentials_in_source_url_are_rejected():
    with pytest.raises(ValueError, match="credentials"):
        record(source_url="https://user:secret@example.org/private")


def test_full_text_record_is_accepted(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    result = registry.ingest(
        record(status=EvidenceStatus.FULL_TEXT, content="Full source text.")
    )
    assert registry.get(result["record_id"])["content"] == "Full source text."


def test_in_memory_database_persists_between_operations():
    registry = EvidenceRegistry(":memory:")
    result = registry.ingest(record())
    assert registry.get(result["record_id"])["title"] == "A research paper"
    assert registry.count() == 1
