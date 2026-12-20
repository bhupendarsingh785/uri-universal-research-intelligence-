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


def test_search_matches_metadata_and_returns_newest_first(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    registry.ingest(record(title="Older quantum paper"))
    registry.ingest(record(
        source_url="https://example.org/new",
        title="New quantum computing paper",
        retrieved_at=NOW.replace(hour=1),
        publisher="Science Lab",
    ))
    results = registry.search("quantum")
    assert [item["title"] for item in results] == [
        "New quantum computing paper",
        "Older quantum paper",
    ]


def test_search_filters_by_acquisition_status(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    registry.ingest(record())
    registry.ingest(record(
        source_url="https://example.org/full",
        status=EvidenceStatus.FULL_TEXT,
        content="Full source text",
    ))
    results = registry.search(status="full_text")
    assert len(results) == 1
    assert results[0]["content"] == "Full source text"


def test_search_pagination_is_bounded_and_stable(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    for index in range(3):
        registry.ingest(record(
            source_url=f"https://example.org/{index}",
            title=f"Paper {index}",
        ))
    first = registry.search(limit=2)
    second = registry.search(limit=2, offset=2)
    assert len(first) == 2
    assert len(second) == 1
    assert first[0]["id"] != second[0]["id"]


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_search_rejects_invalid_page_size(tmp_path, limit):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    with pytest.raises(ValueError, match="limit"):
        registry.search(limit=limit)


def test_search_rejects_negative_offset(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    with pytest.raises(ValueError, match="offset"):
        registry.search(offset=-1)


def test_search_escapes_like_wildcards(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    registry.ingest(record(title="100% reliable research"))
    registry.ingest(record(
        source_url="https://example.org/other",
        title="100x reliable research",
    ))
    results = registry.search("100%")
    assert [item["title"] for item in results] == ["100% reliable research"]


def test_completeness_score_exposes_missing_provenance_without_claiming_truth():
    from uri_core import assess_completeness

    assessment = assess_completeness(record())
    assert assessment.score == 40
    assert assessment.missing_fields == (
        "author", "published_at", "license_name"
    )
    assert "not scientific validity" in assessment.interpretation


def test_complete_full_text_record_has_full_metadata_completeness():
    from uri_core import assess_completeness

    item = record(
        status=EvidenceStatus.FULL_TEXT,
        content="Full text",
        author="A. Researcher",
        published_at=NOW,
        license_name="CC BY 4.0",
    )
    assessment = assess_completeness(item)
    assert assessment.score == 100
    assert assessment.missing_fields == ()


@pytest.mark.parametrize("title", [None, 7, "   "])
def test_rejects_invalid_title_types_or_empty_values(title):
    with pytest.raises((TypeError, ValueError)):
        record(title=title)


@pytest.mark.parametrize("url", [
    "https://example.org:99999/paper",
    "https://example.org:bad/paper",
    "https://[::1/paper",
])
def test_rejects_malformed_url_authorities(url):
    with pytest.raises(ValueError, match="malformed"):
        record(source_url=url)


def test_normalizes_ipv6_authority_without_dropping_brackets():
    item = record(source_url="HTTPS://[2001:db8::1]:443/paper#part")
    assert item.normalized_url == "https://[2001:db8::1]/paper"


def test_normalizes_unicode_hostname_to_idna():
    item = record(source_url="https://bücher.example/paper")
    assert item.normalized_url == "https://xn--bcher-kva.example/paper"


@pytest.mark.parametrize("metadata", [
    None,
    {"bad": object()},
    {"not_finite": float("nan")},
])
def test_rejects_non_json_or_non_finite_metadata(metadata):
    with pytest.raises((TypeError, ValueError), match="metadata"):
        record(metadata=metadata)


def test_rejects_wrong_status_type():
    with pytest.raises(TypeError, match="EvidenceStatus"):
        record(status="full_text")


def test_rejects_non_datetime_published_at():
    with pytest.raises(TypeError, match="published_at"):
        record(published_at="2026-12-20")


def test_metadata_is_deeply_immutable_and_detached_from_input():
    original = {"nested": {"labels": ["science", "physics"]}}
    item = record(metadata=original)
    original["nested"]["labels"].append("mutated")
    assert item.metadata["nested"]["labels"] == ("science", "physics")
    with pytest.raises(TypeError):
        item.metadata["new"] = "value"
    with pytest.raises(TypeError):
        item.metadata["nested"]["new"] = "value"
    with pytest.raises(AttributeError):
        item.metadata["nested"]["labels"].append("mutated")


def test_metadata_round_trips_as_normal_json_containers(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    item = record(metadata={"nested": {"labels": ["science", "physics"]}})
    result = registry.ingest(item)
    assert registry.get(result["record_id"])["metadata"] == {
        "nested": {"labels": ["science", "physics"]}
    }


def test_evidence_revisions_are_append_only_and_deduplicated_by_snapshot(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    first = record()
    initial = registry.ingest(first)
    assert initial["inserted"] is True
    versions = registry.versions(initial["record_id"])
    assert len(versions) == 1
    assert versions[0]["version"] == 1

    changed = record(title="Updated paper title", metadata={"source_kind": "primary", "revision": 2})
    second = registry.ingest_version(changed)
    assert second == {
        "record_id": initial["record_id"],
        "version": 2,
        "record_inserted": False,
        "version_inserted": True,
    }
    duplicate = registry.ingest_version(changed)
    assert duplicate["version"] == 2
    assert duplicate["version_inserted"] is False
    assert registry.get(initial["record_id"])["title"] == "A research paper"
    assert [item["title"] for item in registry.versions(initial["record_id"])] == [
        "A research paper", "Updated paper title"
    ]


def test_evidence_revision_hash_ignores_retrieval_timestamp(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    first = registry.ingest(record())
    later = record(retrieved_at=NOW.replace(hour=2))
    result = registry.ingest_version(later)
    assert result["version"] == 1
    assert result["version_inserted"] is False
    assert len(registry.versions(first["record_id"])) == 1


def test_evidence_revision_migration_backfills_existing_v1_records(tmp_path):
    from uri_core.store import SQLiteEvidenceStore
    target = SQLiteEvidenceStore(tmp_path / "legacy.sqlite3")
    record_id, _ = target.add(record())
    with target._connect() as db:
        db.execute("DROP TABLE evidence_versions")
        db.execute("DELETE FROM schema_migrations WHERE version >= 2")
    reopened = SQLiteEvidenceStore(target.database)
    versions = reopened.get_versions(record_id)
    assert len(versions) == 1
    assert versions[0]["version"] == 1
    assert versions[0]["title"] == "A research paper"
