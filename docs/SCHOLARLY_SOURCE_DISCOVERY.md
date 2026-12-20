# Scholarly Source Discovery

## Current providers

URI now includes two explicit scholarly metadata discovery adapters:

- **Crossref Works API** — bibliographic query, DOI, title, authors, publisher, publication date, work type, and a license URL when the API returns one.
- **arXiv Atom API** — title, abstract, authors, publication timestamp, arXiv identifier/URL, and subject categories.

Use the public API endpoints only; these adapters do not download article PDFs or datasets. They return candidate metadata in the provider-neutral `DiscoveredSource` record.

## Example

```python
from uri_core import ArxivProvider, CrossrefProvider, SourceDiscovery

discovery = SourceDiscovery((
    CrossrefProvider(mailto="research-contact@example.org"),
    ArxivProvider(),
))
results = discovery.search("quantum error correction", limit_per_provider=10)

for provider, records in results.items():
    if provider.endswith("_error"):
        print(provider, records)
        continue
    for record in records:
        print(record.provider, record.title, record.source_url)
```

Replace the example email with a real monitored contact address before using
Crossref in an operational deployment.

## Safety and evidence boundaries

- Discovery is metadata search, not permission to download or reuse full text.
- A DOI, arXiv identifier, title, abstract, author, date, or license URL is a
  provider-supplied claim. URI does not independently verify it.
- A missing license is unknown; it must not be interpreted as open access.
- A license URL is not a legal decision and must be checked against the actual
  work and intended use.
- Provider results are candidates. Before acquisition, the caller must still
  pass the source URL through the independently configured acquisition policy.
- Provider failures are isolated and exposed as a provider-specific error
  marker. Error response bodies and secrets are not returned.
- Responses are capped at 2 MB and requests have configurable timeouts.
- No automatic retry is performed; callers must respect each provider's
  published usage/rate policies.

## Not yet implemented

This is not a general web search engine, domain crawler, source credibility
ranker, robots.txt enforcement service, or automatic source-approval engine.
Crossref and arXiv are the only implemented adapters in this slice. PubMed,
Europe PMC, OpenAlex, NASA, NIST, CERN/HEPData, Materials Project, and other
sources require separate reviewed connectors and tests. No full text, PDF,
dataset, or model-training data is claimed to have been collected by this
metadata discovery capability.

## Verification

Tests in `tests/test_discovery.py` use deterministic fake HTTP responses to
check mapping, validation, provider failure isolation, and XML/JSON parsing.
Live provider availability and rate-limit behavior must be checked separately
in a controlled integration environment.
