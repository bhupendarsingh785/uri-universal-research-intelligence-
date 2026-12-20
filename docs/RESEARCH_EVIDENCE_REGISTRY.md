# Research Evidence Registry — first implemented vertical slice

## Purpose

Store traceable research-source records without conflating metadata discovery with full-text or structured-data acquisition.

## Implemented contract

- Accept absolute HTTP(S) source URLs only; reject embedded credentials.
- Require a non-empty title and timezone-aware retrieval timestamp.
- Preserve publisher, author, publication time, license label, metadata, and acquisition status.
- Distinguish `metadata_only`, `full_text`, and `structured_data`.
- Require content for `full_text`; do not silently attach content to metadata-only records.
- Normalize scheme/host/default port and remove URL fragments. Preserve path and query because they may identify different resources.
- Enforce unique normalized URLs with an atomic insert. A duplicate returns the original record and does not overwrite its provenance.
- Search title, publisher, author, and source URL using parameterized SQL, optional acquisition-status filtering, escaped wildcard input, stable ordering, and bounded pagination.
- Calculate a transparent five-field provenance metadata completeness score and list missing fields. This is explicitly not a source-credibility or scientific-truth score.
- Persist records in SQLite with parameterized SQL and a transaction boundary.

## Public API

```python
from datetime import datetime, timezone
from uri_core import EvidenceRecord, EvidenceRegistry

registry = EvidenceRegistry("data/uri.sqlite3")
record = EvidenceRecord(
    source_url="https://example.org/research/123",
    title="Example research record",
    retrieved_at=datetime.now(timezone.utc),
)
result = registry.ingest(record)
```

The result contains `record_id` and `inserted`. Use `get(record_id)` to read the stored record, `count()` for the record count, and `search(query, status, limit, offset)` for bounded metadata search. Search covers title, publisher, author, and source URL; wildcard characters in user input are escaped. Results are ordered newest retrieval first. Page size is restricted to 1–100 and offsets cannot be negative.

## Explicit non-goals in this slice

This module does not crawl websites, bypass access controls, interpret robots directives, download datasets, train models, assess scientific truth, or provide a user-facing search interface. Those capabilities require separately specified connectors, policy enforcement, quality evaluation, and tests.

## Verification

Run `python -m pip install -e ".[dev]"` and `python -m pytest`. CI repeats the suite on Python 3.11, 3.12, and 3.13.

## Known limitations

- URL deduplication is exact after conservative normalization; cross-URL mirrors and semantic duplicates need a later, evidence-preserving deduplication design.
- SQLite is the initial local persistence adapter, not a final multi-user distributed storage decision.
- License metadata is recorded as supplied; this module does not determine legal permissions.

## Bounded research text acquisition — first connector boundary

URI now includes a deliberately narrow HTTP text fetcher. It is configured with exact HTTPS host names that an operator has allow-listed **and** reviewed for source terms. It refuses plain HTTP, embedded credentials, non-standard ports, unapproved hosts, and implicit redirects. It sends a descriptive User-Agent, applies a request timeout and a strict response-byte cap, and accepts only text/plain, text/html, JSON, and XML media types.

The fetcher returns a structured outcome for success, blocked requests, rate limits, HTTP errors, oversized responses, unsupported media types, timeouts, network errors, and decode errors. It does not retry automatically; a caller must implement source-specific retry policy without violating published rate limits. Redirect targets must be reviewed and allow-listed explicitly before a separate request.

Example:

```python
from uri_core import SourcePolicy, TextSourceFetcher

policy = SourcePolicy(
    allowed_hosts=frozenset({"api.example.org"}),
    terms_reviewed_hosts=frozenset({"api.example.org"}),
    max_bytes=500_000,
    timeout_seconds=8,
)
result = TextSourceFetcher(policy).fetch("https://api.example.org/public-record")
if result.status == "success":
    # Treat result.text as untrusted source material; preserve its provenance.
    print(result.text)
```

This is a transport boundary, not a complete research acquisition pipeline. It does not parse scholarly formats, interpret robots.txt, determine copyright/license permissions, crawl links, download binary datasets, validate scientific claims, or automatically ingest fetched text into the Evidence Registry. Those require separately tested components. Operators must confirm source terms and collection permissions before allow-listing a host. Do not use broad wildcard host entries.


## Evidence revisions and schema migration v2

SQLite evidence storage now records schema migration versions 1 and 2. Migration v2 adds an append-only `evidence_versions` table and backfills one initial version for every record already present in a v1 database. Each version stores a SHA-256 fingerprint over source URL, title, publisher/author, publication date, license label, acquisition status, content and normalized metadata. Retrieval timestamp is retained as provenance but excluded from the content fingerprint, so a repeat fetch of unchanged evidence does not create a false content revision.

- `EvidenceRegistry.ingest(record)` preserves the original deduplication behavior: a duplicate normalized URL does not overwrite the canonical record or create a revision.
- `EvidenceRegistry.ingest_version(record)` explicitly appends a changed snapshot for an existing URL.
- `EvidenceRegistry.versions(record_id)` returns the ordered immutable snapshot history.
- Acquisition attempts append a new version only when the evidence fingerprint changes; all attempts remain separately recorded.

This preserves original evidence and makes changes inspectable. It is not yet claim-level evidence versioning, a distributed event store, or a full provenance graph.


## Claim-level evidence citations and verification — schema migration v3

Migration v3 adds claims, claim-to-evidence-version links, verification decisions, and explicit claim-conflict records. A citation can point to an exact immutable evidence version and, when full text exists, a quote with exact character offsets; the quote is checked against the stored version before insertion. Claims distinguish facts, inferences, calculations, hypotheses and recommendations. Verification is a recorded reviewer/agent decision, not an automatic truth oracle: a claim cannot be marked verified without at least one supporting citation, and unresolved contradictory evidence or claim conflicts block verified status. Contradictions are preserved and mark affected claims conflicted.

The current implementation provides claim records, citation provenance, exact quote spans, verification history, conflict links and bounded lexical claim search. It does not yet perform semantic entailment, source-independence analysis, statistical meta-analysis, vector/hybrid retrieval or automatic contradiction discovery. Those require separately evaluated model/reranking components and must not be inferred from a stored verification label.
