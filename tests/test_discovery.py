from __future__ import annotations

import json
from io import BytesIO

import pytest

from uri_core.discovery import (
    ArxivProvider, CrossrefProvider, EuropePMCProvider, OpenAlexProvider,
    PubMedProvider, SourceDiscovery, _NoRedirectHandler,
)


def test_default_discovery_redirect_handler_refuses_redirects():
    handler = _NoRedirectHandler()
    assert handler.redirect_request(
        req=None, fp=None, code=302, msg="Found", headers={}, newurl="https://other.example/"
    ) is None



class FakeResponse:
    def __init__(self, payload: bytes, status: int = 200, headers=None):
        self.payload = payload
        self.status = status
        from email.message import Message
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value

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


def test_openalex_maps_work_authors_year_and_rate_limit_metadata():
    payload = {"results": [{
        "id": "https://openalex.org/W123",
        "doi": "https://doi.org/10.5555/example",
        "title": "A quantum materials study",
        "publication_year": 2025,
        "authorships": [
            {"author": {"display_name": "Ada Lovelace"}},
            {"author": {"display_name": "Grace Hopper"}},
        ],
        "primary_location": {"source": {"display_name": "Example Journal"}},
        "open_access": {"is_oa": True, "license": "cc-by"},
    }]}
    calls = []
    def opener(request, timeout):
        calls.append((request, timeout))
        return FakeResponse(
            json.dumps(payload).encode(),
            headers={"X-RateLimit-Remaining": "9500", "Retry-After": "1"},
        )
    record = OpenAlexProvider(
        mailto="uri@example.org", api_key="test-token", opener=opener
    ).search("quantum materials", 5)[0]
    request = calls[0][0]
    assert request.get_header("Authorization") == "Bearer test-token"
    assert "mailto=uri%40example.org" in request.full_url
    assert record.source_id == "W123"
    assert record.source_url == "https://doi.org/10.5555/example"
    assert record.authors == ("Ada Lovelace", "Grace Hopper")
    assert record.publisher == "Example Journal"
    assert record.published_at.year == 2025
    assert record.metadata["provider_license_claim"] == "cc-by"
    assert record.metadata["rate_limit_headers"]["X-RateLimit-Remaining"] == "9500"


def test_openalex_skips_malformed_records_and_rejects_bad_response_shape():
    payload = {"results": [
        None,
        {"id": "https://evil.example/W1", "title": "Untrusted"},
        {"id": "https://openalex.org/W2", "title": "Valid"},
    ]}
    provider = OpenAlexProvider(
        opener=lambda request, timeout: FakeResponse(json.dumps(payload).encode())
    )
    assert [item.source_id for item in provider.search("test")] == ["W2"]
    broken = OpenAlexProvider(
        opener=lambda request, timeout: FakeResponse(b'{"results": "bad"}')
    )
    with pytest.raises(ValueError, match="results"):
        broken.search("test")


def test_openalex_validates_credentials_and_uses_bounded_timeout():
    with pytest.raises(ValueError, match="api_key"):
        OpenAlexProvider(api_key="bad token")
    with pytest.raises(ValueError, match="mailto"):
        OpenAlexProvider(mailto="not-an-email")


def test_openalex_and_source_policy_are_exported_as_public_core_apis():
    from uri_core import (
        OpenAlexProvider as PublicOpenAlexProvider,
        SourceAction,
        SourcePolicyRecord,
        SourcePolicyRegistry,
    )
    assert PublicOpenAlexProvider is OpenAlexProvider
    assert SourceAction.METADATA.value == "metadata"
    assert SourcePolicyRecord.__name__ == "SourcePolicyRecord"
    assert SourcePolicyRegistry.__name__ == "SourcePolicyRegistry"


def test_pubmed_search_uses_sequential_esearch_then_esummary_and_maps_metadata():
    search = {"esearchresult": {"idlist": ["12345", "67890"]}}
    summary = {"result": {
        "uids": ["12345", "67890"],
        "12345": {
            "uid": "12345", "title": "A PubMed research article",
            "authors": [{"name": "Ada Lovelace"}],
            "fulljournalname": "Example Medical Journal",
            "pubdate": "2025 Jan 12",
            "articleids": [{"idtype": "pubmed", "value": "12345"},
                           {"idtype": "doi", "value": "10.5555/pubmed"}],
            "pubtype": ["Journal Article"],
        },
        "67890": {"uid": "67890", "title": "Second article", "authors": []},
    }}
    calls = []
    def opener(request, timeout):
        calls.append(request.full_url)
        payload = search if "esearch.fcgi" in request.full_url else summary
        return FakeResponse(json.dumps(payload).encode())
    records = PubMedProvider(email="dev@example.org", tool="URIResearch", opener=opener).search("neuroscience", 5)
    assert len(calls) == 2
    assert "esearch.fcgi" in calls[0] and "esummary.fcgi" in calls[1]
    assert all("email=dev%40example.org" in call and "tool=URIResearch" in call for call in calls)
    assert records[0].provider == "pubmed"
    assert records[0].source_id == "12345"
    assert records[0].source_url == "https://pubmed.ncbi.nlm.nih.gov/12345/"
    assert records[0].authors == ("Ada Lovelace",)
    assert records[0].published_at.isoformat() == "2025-01-12T00:00:00+00:00"
    assert records[0].metadata["doi"] == "10.5555/pubmed"


def test_pubmed_empty_search_does_not_issue_esummary_request():
    calls = []
    def opener(request, timeout):
        calls.append(request.full_url)
        return FakeResponse(b'{"esearchresult":{"idlist":[]}}')
    assert PubMedProvider(email="dev@example.org", opener=opener).search("no match") == ()
    assert len(calls) == 1


def test_pubmed_validates_registered_contact_and_api_key():
    with pytest.raises(ValueError, match="email"):
        PubMedProvider(email="invalid")
    with pytest.raises(ValueError, match="tool"):
        PubMedProvider(email="dev@example.org", tool="URI Research")
    with pytest.raises(ValueError, match="api_key"):
        PubMedProvider(email="dev@example.org", api_key="bad token")


def test_pubmed_sends_api_key_without_exposing_it_in_user_agent():
    calls = []
    def opener(request, timeout):
        calls.append(request)
        return FakeResponse(b'{"esearchresult":{"idlist":[]}}')
    PubMedProvider(email="dev@example.org", api_key="secret-token", opener=opener).search("test")
    assert "api_key=secret-token" in calls[0].full_url
    assert "secret-token" not in calls[0].get_header("User-agent")

def test_pubmed_uses_shared_rate_limiter_before_each_http_request():
    search = {"esearchresult": {"idlist": ["12345"]}}
    summary = {"result": {"uids": ["12345"], "12345": {
        "uid": "12345", "title": "A PubMed result", "authors": []
    }}}
    waits = []
    calls = []

    class Limiter:
        def wait(self, provider):
            waits.append(provider)

    def opener(request, timeout):
        calls.append(request.full_url)
        payload = search if "esearch.fcgi" in request.full_url else summary
        return FakeResponse(json.dumps(payload).encode())

    records = PubMedProvider(
        email="dev@example.org", opener=opener, rate_limiter=Limiter()
    ).search("test")
    assert len(records) == 1
    assert waits == ["pubmed", "pubmed"]
    assert len(calls) == 2


def test_provider_rejects_invalid_rate_limiter_before_network():
    called = []
    provider = OpenAlexProvider(
        opener=lambda request, timeout: called.append(request) or FakeResponse(b'{"results": []}'),
        rate_limiter=object(),
    )
    with pytest.raises(TypeError, match="wait"):
        provider.search("test")
    assert called == []


def test_rate_limiter_is_exported_from_public_package():
    from uri_core import SQLiteRateLimiter as PublicRateLimiter
    from uri_core.rate_limit import SQLiteRateLimiter
    assert PublicRateLimiter is SQLiteRateLimiter
