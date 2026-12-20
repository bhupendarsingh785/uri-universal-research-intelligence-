from __future__ import annotations

import json
from io import BytesIO

import pytest

from uri_core.discovery import ArxivProvider, CrossrefProvider, SourceDiscovery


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
    assert result["broken_error"] == ("TimeoutError",)


def test_discovery_rejects_duplicate_provider_names():
    class Provider:
        name = "same"

        def search(self, query, limit=10):
            return ()

    with pytest.raises(ValueError, match="unique"):
        SourceDiscovery((Provider(), Provider()))
