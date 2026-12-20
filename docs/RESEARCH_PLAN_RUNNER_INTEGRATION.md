# Research Plan → Runner Integration

## Status

Implemented on `uri/research-plan-contract` as the first end-to-end execution bridge.

## Public API

```python
from uri_core import ResearchPlan, ResearchTopic, ResearchPlanRunner
from uri_core import SourcePolicy, TextSourceFetcher

plan = ResearchPlan(
    goal="Compare evidence for a research question",
    topics=(
        ResearchTopic(
            name="Topic A",
            subquestions=("What does the evidence show?",),
            source_urls=("https://approved.example/source",),
        ),
    ),
    max_workers=4,
)

policy = SourcePolicy(
    allowed_hosts=frozenset({"approved.example"}),
    terms_reviewed_hosts=frozenset({"approved.example"}),
)
fetcher = TextSourceFetcher(policy)
results = ResearchPlanRunner(fetcher).run(plan)
```

## Execution contract

1. The caller creates and reviews an immutable `ResearchPlan`.
2. The caller injects a fetcher with a callable `fetch(url)` method.
3. `ResearchPlanRunner` rejects non-plan inputs and uses the plan's
   `max_workers` value when constructing `MultiTopicResearchRunner`.
4. The existing runner deduplicates shared URLs within the batch, preserves
   topic/source order, and isolates per-source exceptions.
5. The fetcher remains the security boundary. Candidate URLs in a plan are
   not automatically approved. `TextSourceFetcher` still enforces HTTPS,
   exact host allow-listing, terms-reviewed hosts, timeouts, byte limits,
   supported text content types, and explicit redirect refusal.

## Deliberate limitations

- This bridge does not discover URLs or crawl domains.
- It does not automatically approve source terms or add hosts to policy.
- Persistence is available through the separate `EvidenceRegistry.ingest_research_results` call; the runner itself remains side-effect free.
- HTML metadata and visible text extraction is implemented; PDF, datasets, scientific formats, and citation parsing remain unsupported.
- It does not score source truthfulness or synthesize/resolve conflicting claims.
- A caller must explicitly configure and inject a policy-enforcing fetcher.

## Tests

`tests/test_plan_runner.py` checks successful execution, topic/source order,
policy-blocked outcomes, invalid plan input, and fetcher contract validation.


## Evidence and attempt persistence

The `EvidenceRegistry.ingest_research_results(results)` service now persists
runner outcomes. Each topic/source outcome creates an append-only row in
`research_attempts`, including status, HTTP status, content type, byte count,
detail, timestamp, and optional evidence-record link. Successful non-empty text
is stored as `full_text`; successful empty responses are metadata-only.
Blocked, rate-limited, HTTP, timeout, decode, and network failures remain in
the attempt ledger and are not mislabeled as collected evidence.

Evidence insertion and its corresponding attempt row are committed in one
SQLite transaction. Evidence remains URL-deduplicated (first record wins),
while every repeat attempt is retained. The current fallback title is the
source URL and is explicitly marked with `title_origin=source_url_fallback`;
publisher, author, publication date, and license are not invented.

Example after running a plan:

```python
results = ResearchPlanRunner(fetcher).run(plan)
summary = registry.ingest_research_results(results)
attempts = registry.search_attempts(topic="Topic A")
```

The persistence API does not yet extract publisher/title/date/license from
documents, parse PDFs or datasets, or provide a distributed database.

## HTML metadata extraction

When a successful acquisition has content type `text/html`, the registry uses
`uri_core.metadata.extract_html_page` to extract conservative metadata from
standard HTML title/meta/link elements and visible text. Supported fields are
title (Open Graph, Twitter, then title element), author, publisher/site name,
publication timestamp, license label or license link, and canonical URL.
Script, style, noscript, template, and SVG contents are excluded from visible
text. No scripts are executed and no follow-up network requests are made.

Metadata values are untrusted source-provided claims, not verified facts.
Malformed publication dates are omitted. If a title is unavailable, the source
URL remains a clearly marked fallback. The canonical URL is retained as
metadata; it does not silently replace the requested source URL or bypass
acquisition policy.

Tests: `tests/test_metadata.py` and the HTML ingestion regression in
`tests/test_research_persistence.py`.
