from __future__ import annotations

import json
from io import BytesIO

import pytest

from uri_core.discovery import ArxivProvider, CrossrefProvider, EuropePMCProvider, SourceDiscovery


class FakeResponse:
    def __init__(self, payload: bytes, status: int = 200):
        self.payload = payload
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.payload[:size]


def test_crossref_maps_doi_authors_date_and_license():
    payload = {
        "message": {
            "items": [{
                "DOI": "10.1234/example",
                "title": ["A research result"],
                "publisher": "Example Press",
                "author": [{"given": "Ada", "family": "Lovelace"}],
                "published": {"date-parts": [[2025, 4, 3]]},
                "license": [{"URL": "https://creativecommons.org/licenses/by/4.0/"}],
                "type": "journal-article",
            }]
        }
    }
    calls = []

    def opener(request, timeout):
        calls.append((request.full_url, timeout))
        return FakeResponse(json.dumps(payload).encode())

    records = CrossrefProvider("uri@example.org", opener=opener).search("quantum", 5)

    assert len(records) == 1
    item = records[0]
    assert item.provider == "crossref"
    assert item.source_id == "10.1234/example"
    assert item.source_url == "https://doi.org/10.1234/example"
    assert item.authors == ("Ada Lovelace",)
    assert item.publisher == "Example Press"
    assert item.published_at.isoformat() == "2025-04-03T00:00:00+00:00"
    assert item.license_url.endswith("by/4.0/")
    assert "query.bibliographic=quantum" in calls[0][0]


def test_arxiv_parses_atom_results_without_fetching_paper_pdf():
    atom = b"""<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>https://arxiv.org/abs/2601.01234</id>
        <title>  A new method for learning  </title>
        <published>2026-01-04T12:00:00Z</published>
        <summary>Short abstract text.</summary>
        <author><name>Grace Hopper</name></author>
        <category term="cs.LG"/>
      </entry>
    </feed>"""

    provider = ArxivProvider(opener=lambda request, timeout: FakeResponse(atom))
    records = provider.search("machine learning", 3)

    assert len(records) == 1
    assert records[0].source_id.endswith("2601.01234")
    assert records[0].title == "A new method for learning"
    assert records[0].authors == ("Grace Hopper",)
    assert records[0].abstract == "Short abstract text."
    assert records[0].metadata["categories"] == ("cs.LG",)


@pytest.mark.parametrize("query,limit", [("", 2), ("valid", 0), ("valid", 51), (" ", 2)])
def test_provider_rejects_invalid_query_and_limits(query, limit):
    provider = ArxivProvider(opener=lambda request, timeout: FakeResponse(b"<feed/>"))
    with pytest.raises(ValueError):
        provider.search(query, limit)


def test_discovery_isolates_provider_failure():
    class Broken:
        name = "broken"

        def search(self, query, limit=10):
            raise TimeoutError("private network detail")

    class Working:
        name = "working"

        def search(self, query, limit=10):
            return ()

    result = SourceDiscovery((Broken(), Working())).search("materials science")

    assert result["working"] == ()
    assert result["broken"] == ()
    assert result["broken_error"] == "TimeoutError"


def test_discovery_rejects_duplicate_provider_names():
    class Provider:
        name = "same"

        def search(self, query, limit=10):
            return ()

    with pytest.raises(ValueError, match="unique"):
        SourceDiscovery((Provider(), Provider()))


def test_crossref_ignores_malformed_author_and_license_fields():
    payload = {"message": {"items": [{
        "DOI": "10.1234/safe",
        "title": ["Safe record"],
        "author": None,
        "license": {"unexpected": "shape"},
    }]}}
    provider = CrossrefProvider(
        "uri@example.org",
        opener=lambda request, timeout: FakeResponse(json.dumps(payload).encode()),
    )
    records = provider.search("safe")
    assert len(records) == 1
    assert records[0].authors == ()
    assert records[0].license_url is None


def test_crossref_skips_malformed_items_without_aborting_batch():
    payload = {"message": {"items": [
        None,
        {"DOI": "10.1234/valid", "title": ["Valid"]},
        {"DOI": ["bad"], "title": ["Invalid DOI shape"]},
    ]}}
    provider = CrossrefProvider(
        "uri@example.org",
        opener=lambda request, timeout: FakeResponse(json.dumps(payload).encode()),
    )
    records = provider.search("safe")
    assert [record.title for record in records] == ["Valid"]


def test_europe_pmc_maps_identifiers_abstract_and_metadata():
    payload = {"resultList": {"result": [{
        "title": "A Europe PMC paper",
        "pmid": "12345",
        "pmcid": "PMC98765",
        "doi": "10.5555/example",
        "authorList": {"author": [{"fullName": "Ada Lovelace"}]},
        "journalTitle": "Example Journal",
        "firstPublicationDate": "2025-04-03",
        "abstractText": "A short abstract.",
        "isOpenAccess": "Y",
        "license": "CC BY",
    }]}}
    calls = []

    def opener(request, timeout):
        calls.append(request.full_url)
        return FakeResponse(json.dumps(payload).encode())

    records = EuropePMCProvider(opener=opener).search("quantum", 4)
    assert len(records) == 1
    record = records[0]
    assert record.provider == "europe_pmc"
    assert record.source_id == "doi:10.5555/example"
    assert record.source_url == "https://doi.org/10.5555/example"
    assert record.authors == ("Ada Lovelace",)
    assert record.publisher == "Example Journal"
    assert record.abstract == "A short abstract."
    assert record.metadata["pmcid"] == "PMC98765"
    assert record.metadata["is_open_access"] == "Y"
    assert record.metadata["license"] == "CC BY"
    assert "resultType=core" in calls[0]


def test_europe_pmc_uses_pmcid_or_pmid_when_doi_is_missing():
    payload = {"resultList": {"result": [
        {"title": "PMC record", "pmcid": "PMC123"},
        {"title": "PubMed record", "pmid": "456"},
    ]}}
    provider = EuropePMCProvider(
        opener=lambda request, timeout: FakeResponse(json.dumps(payload).encode())
    )
    records = provider.search("biology")
    assert records[0].source_url.endswith("/PMC/PMC123")
    assert records[1].source_url.endswith("/MED/456")


@pytest.mark.parametrize("timeout", [0, -1, 61, True, "10"])
def test_provider_rejects_invalid_timeout(timeout):
    with pytest.raises(ValueError):
        EuropePMCProvider(timeout=timeout)


def test_discovery_bounds_query_length():
    with pytest.raises(ValueError, match="500"):
        ArxivProvider().search("x" * 501)


def test_discovery_isolates_malformed_json_and_http_errors():
    class BadJson:
        name = "badjson"

        def search(self, query, limit=10):
            raise ValueError("malformed payload")

    class HttpFailure:
        name = "http_failure"

        def search(self, query, limit=10):
            raise RuntimeError("HTTP response body must not escape")

    class Working:
        name = "working_after_failures"

        def search(self, query, limit=10):
            return ()

    result = SourceDiscovery((BadJson(), HttpFailure(), Working())).search("research")
    assert result["working_after_failures"] == ()
    assert result["badjson_error"] == "ValueError"
    assert result["http_failure_error"] == "RuntimeError"


def test_arxiv_skips_entries_with_non_arxiv_identifier():
    atom = b"""<feed xmlns="http://www.w3.org/2005/Atom">
      <entry><id>https://example.org/not-arxiv</id><title>Untrusted</title></entry>
      <entry><id>https://arxiv.org/abs/2601.00001</id><title>Valid</title></entry>
    </feed>"""
    provider = ArxivProvider(opener=lambda request, timeout: FakeResponse(atom))
    records = provider.search("topic")
    assert [record.title for record in records] == ["Valid"]


def test_provider_rejects_non_success_http_status():
    provider = ArxivProvider(
        opener=lambda request, timeout: FakeResponse(b"{}", status=503)
    )
    with pytest.raises(RuntimeError, match="503"):
        provider.search("topic")


def test_provider_rejects_oversized_response():
    provider = EuropePMCProvider(
        opener=lambda request, timeout: FakeResponse(b"x" * 2_000_001)
    )
    with pytest.raises(ValueError, match="2 MB"):
        provider.search("topic")
