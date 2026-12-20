# Scholarly Source Discovery

## Current providers

URI now includes three explicit scholarly metadata discovery adapters:

- **Crossref Works API** — bibliographic query, DOI, title, authors, publisher, publication date, work type, and a license URL when the API returns one.
- **arXiv Atom API** — title, abstract, authors, publication timestamp, arXiv identifier/URL, and subject categories.
- **Europe PMC REST API** — title, DOI/PMID/PMCID, authors, journal, publication date, abstract, and provider-reported open-access/license metadata when present.\n- **PubMed E-utilities** — sequential ESearch + ESummary citation metadata, PMID, DOI where supplied, authors, journal and publication date; no abstract/full-text retrieval in this adapter.\n- **OpenAlex Works API** — bounded metadata search with optional API key and rate-limit header capture.

Use the public API endpoints only; these adapters do not download article PDFs or datasets. They return candidate metadata in the provider-neutral `DiscoveredSource` record.

## Example

```python
from uri_core import ArxivProvider, CrossrefProvider, EuropePMCProvider, OpenAlexProvider, PubMedProvider, SourceDiscovery

discovery = SourceDiscovery((
    CrossrefProvider(mailto="research-contact@example.org"),
    ArxivProvider(),
    EuropePMCProvider(),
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
- Responses are capped at 2 MB; query length, result limits, and request timeouts are bounded.
- No automatic retry is performed; callers must respect each provider's
  published usage/rate policies.

## Not yet implemented

This is not a general web search engine, domain crawler, source credibility
ranker, robots.txt enforcement service, or automatic source-approval engine.
Crossref, arXiv, Europe PMC, OpenAlex and PubMed E-utilities are implemented metadata adapters in this slice. NASA, NIST, CERN/HEPData, Materials Project, and other
sources require separate reviewed connectors and tests. No full text, PDF,
dataset, or model-training data is claimed to have been collected by this
metadata discovery capability.

## Verification

Tests in `tests/test_discovery.py` use deterministic fake HTTP responses to
check mapping, validation, provider failure isolation, and XML/JSON parsing.
Live provider availability and rate-limit behavior must be checked separately
in a controlled integration environment.

## OpenAlex adapter

`OpenAlexProvider` adds bounded Works metadata discovery. It supports optional contact email (`mailto`) for the polite pool and an optional API key sent as a Bearer token (never embedded in source code by the adapter). It maps OpenAlex work IDs, DOI, title, authors, publication year, venue, open-access flags, and the provider-reported license label. Rate-limit and `Retry-After` response headers are retained as metadata when supplied. The optional shared `SQLiteRateLimiter` coordinates request spacing across workers sharing its database. Shared `Retry-After` cooldowns, 429 retry scheduling, provider credit budgets and cursor pagination remain outstanding; credentials must not be rotated to evade quotas. This adapter does not retrieve full text or authorize reuse; the source policy registry remains a separate gate.


## PubMed E-utilities adapter

`PubMedProvider` uses sequential ESearch + ESummary requests for citation metadata. It maps PMID, DOI when available, title, authors, journal and publication date. The adapter includes configurable contact email and tool identifier plus optional API key. It does not fetch abstracts, full text, PDFs or bulk XML. Cross-process rate scheduling, 429-aware retry scheduling, live provider checks and full-text/PMC policy-specific acquisition are not implemented by this adapter. NCBI's current guidance and usage expectations must be rechecked before production: https://www.ncbi.nlm.nih.gov/home/about/policies/ and https://www.ncbi.nlm.nih.gov/books/NBK25501/.


## Shared provider rate scheduling

`SQLiteRateLimiter` provides atomic request-slot reservations in a file-backed SQLite database. Multiple URI worker processes coordinate only when they share the same database file. Each provider adapter accepts an optional `rate_limiter` implementing `wait(provider_name)` and reserves one slot before each outbound HTTP request; PubMed therefore reserves separately for ESearch and ESummary.

Example (the intervals below are illustrative operator configuration, **not** published quota recommendations):

```python
from uri_core import SQLiteRateLimiter, PubMedProvider, OpenAlexProvider

limiter = SQLiteRateLimiter(
    "/var/lib/uri/provider-rate.sqlite3",
    intervals={
        "pubmed": configured_pubmed_interval_seconds,
        "openalex": configured_openalex_interval_seconds,
    },
)
pubmed = PubMedProvider(email="contact@example.org", rate_limiter=limiter)
openalex = OpenAlexProvider(rate_limiter=limiter)
```

The operator must set intervals from each provider's current official policy and deployment-wide account/key configuration. No quota is hard-coded, and credentials are never rotated to evade limits. A reserved slot may be wasted if a worker crashes after reserving it; this is deliberately safer than issuing requests too early. Use a durable local/shared filesystem with SQLite locking semantics appropriate to the deployment; this is not a distributed scheduler for arbitrary network filesystems.

**Current boundary:** this component performs proactive spacing only. It does not yet parse `Retry-After` into a shared cooldown, schedule HTTP 429 retries, coordinate provider credit budgets, or implement cursor pagination. Those remain explicit follow-up work. Without a configured limiter, adapters retain their previous behavior for backwards compatibility; production deployment must inject one into every worker.
