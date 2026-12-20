from __future__ import annotations

from uri_core import EvidenceRegistry
from uri_core.acquisition import AcquisitionResult, AcquisitionStatus
from uri_core.research import TopicSourceResult


def test_registry_persists_successful_text_and_attempt_provenance(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    results = (
        TopicSourceResult(
            topic="Quantum",
            source_url="https://science.example/paper",
            acquisition=AcquisitionResult(
                url="https://science.example/paper",
                status=AcquisitionStatus.SUCCESS,
                http_status=200,
                content_type="text/plain",
                text="Observed result with evidence.",
                bytes_received=30,
            ),
        ),
    )

    summary = registry.ingest_research_results(results)

    assert summary["attempts_saved"] == 1
    assert summary["evidence_inserted"] == 1
    evidence = registry.get(summary["evidence_record_ids"][0])
    assert evidence["status"] == "full_text"
    assert evidence["content"] == "Observed result with evidence."
    assert evidence["metadata"]["topic"] == "Quantum"
    attempt = registry.search_attempts(topic="Quantum")[0]
    assert attempt["status"] == "success"
    assert attempt["http_status"] == 200
    assert attempt["evidence_record_id"] == evidence["id"]


def test_registry_records_blocked_and_failed_attempts_without_fake_evidence(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    results = (
        TopicSourceResult(
            topic="Robotics",
            source_url="https://blocked.example/paper",
            acquisition=AcquisitionResult(
                url="https://blocked.example/paper",
                status=AcquisitionStatus.BLOCKED,
                detail="host is not allow-listed",
            ),
        ),
        TopicSourceResult(
            topic="Robotics",
            source_url="https://offline.example/data",
            acquisition=AcquisitionResult(
                url="https://offline.example/data",
                status=AcquisitionStatus.NETWORK_ERROR,
                detail="network request failed",
            ),
        ),
    )

    summary = registry.ingest_research_results(results)

    assert summary["attempts_saved"] == 2
    assert summary["evidence_inserted"] == 0
    assert summary["evidence_record_ids"] == [None, None]
    assert registry.count() == 0
    assert {item["status"] for item in registry.search_attempts()} == {
        "blocked", "network_error"
    }


def test_registry_keeps_each_attempt_when_source_evidence_is_deduplicated(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    url = "https://science.example/shared"
    result = TopicSourceResult(
        topic="AI",
        source_url=url,
        acquisition=AcquisitionResult(
            url=url, status=AcquisitionStatus.SUCCESS,
            text="Shared source text.", bytes_received=19,
        ),
    )

    first = registry.ingest_research_results((result,))
    second = registry.ingest_research_results((result,))

    assert first["evidence_inserted"] == 1
    assert second["evidence_inserted"] == 0
    assert second["evidence_duplicates"] == 1
    assert registry.count() == 1
    assert registry.attempt_count() == 2


def test_registry_rejects_mismatched_source_and_acquisition_url(tmp_path):
    import pytest

    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    result = TopicSourceResult(
        topic="AI",
        source_url="https://one.example/paper",
        acquisition=AcquisitionResult(
            url="https://two.example/paper", status=AcquisitionStatus.BLOCKED
        ),
    )
    with pytest.raises(ValueError, match="match"):
        registry.ingest_research_results((result,))
    assert registry.attempt_count() == 0

def test_registry_extracts_html_metadata_and_does_not_store_markup(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    url = "https://science.example/article"
    html = """<html><head><title>Fallback</title>
      <meta property="og:title" content="Quantum discovery">
      <meta name="author" content="A. Researcher">
      <meta property="og:site_name" content="Open Science">
      <meta name="license" content="CC BY 4.0">
    </head><body><article><p>Evidence-backed content.</p>
      <script>ignore_this()</script></article></body></html>"""
    result = TopicSourceResult(
        topic="Quantum",
        source_url=url,
        acquisition=AcquisitionResult(
            url=url, status=AcquisitionStatus.SUCCESS, http_status=200,
            content_type="text/html", text=html, bytes_received=len(html.encode()),
        ),
    )

    summary = registry.ingest_research_results((result,))
    evidence = registry.get(summary["evidence_record_ids"][0])

    assert evidence["title"] == "Quantum discovery"
    assert evidence["author"] == "A. Researcher"
    assert evidence["publisher"] == "Open Science"
    assert evidence["license_name"] == "CC BY 4.0"
    assert evidence["content"] == "Evidence-backed content."
    assert "<html>" not in evidence["content"]
    assert "ignore_this" not in evidence["content"]
