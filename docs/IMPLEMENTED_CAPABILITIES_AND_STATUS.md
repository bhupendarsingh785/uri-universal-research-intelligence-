> **Historical snapshot warning (2026-12-20):** This document describes an older repository snapshot and is not the current branch inventory. Its original snapshot branch/commit and capability tables are retained for audit history only. For the current candidate branch, exact-head CI evidence, implemented capabilities and open limitations, use [URI_CURRENT_VERIFICATION_STATUS_2026-12-20.md](URI_CURRENT_VERIFICATION_STATUS_2026-12-20.md) and [PRODUCTION_OPERATIONS_AND_RELEASE_GATES.md](PRODUCTION_OPERATIONS_AND_RELEASE_GATES.md). Do not use the historical status tables below as present-tense claims.

---

# URI — Implemented Capabilities and Current Engineering Status

**Document type:** Evidence-based implementation inventory  
**Project:** URI — Universal Research Intelligence  
**Repository:** `bhupendarsingh785/uri-universal-research-intelligence-`  
**Snapshot branch:** `uri/research-plan-contract`  
**Snapshot commit:** `d4384ca740feeafa67b57e7ca60c9342594c0d1c`  
**Status date:** 2026-12-20  
**Purpose:** Record what is actually present in the repository, how the implemented parts behave, what has and has not been verified, and what remains to build.

> This is an implementation inventory, not a claim that URI is a finished autonomous research intelligence platform. A documented requirement, a code module, a passing test, and a production-ready capability are four different things. This document keeps those distinctions explicit.

---

## 1. Product purpose and operating principles

URI is intended to become a modular research and engineering platform that can discover and retrieve trustworthy information, preserve evidence and provenance, reason with uncertainty, maintain durable project memory, coordinate specialist agents, build software, execute explicitly permitted workflows, and continuously verify its work.

The repository charter and master requirements establish these engineering rules:

- Do not present unfinished, duplicate, placeholder, or prototype-only features as complete.
- Do not create empty module shells merely to make the project appear larger.
- Implement complete vertical slices with contracts, error handling, tests, documentation, and operational behavior.
- Trace requirements to designs, implementation, tests, and release evidence.
- After meaningful changes, run relevant checks, diagnose root causes, add regression tests, and rerun affected tests.
- Never hide, delete, skip, weaken, or make failing tests non-blocking merely to obtain a green result.
- Keep defect records with reproduction, expected/actual behavior, root cause, affected component/commit, fix, regression test, and retest evidence.
- Report verified scope, failures, residual risks, and untested areas honestly. Zero defects cannot be promised.
- Treat security, privacy, source provenance, licensing/terms, and least privilege as foundational.
- Distinguish retrieved evidence, metadata-only records, calculations, hypotheses, and model-generated inference.
- Make external model/API use and its cost explicit and configurable.

## 2. Repository and implementation snapshot

The inspected Python package is `uri-core`, version `0.1.0`, requiring Python `>=3.11`. The package uses setuptools, has no mandatory third-party runtime dependencies, and declares pytest as a development extra.

Current source modules observed under `src/uri_core/`:

| Module | Observed responsibility | Implementation boundary |
|---|---|---|
| `models.py` | Evidence status and validated evidence-record model | Does not prove source truth or fetch sources |
| `store.py` | SQLite persistence, duplicate protection, metadata search | Local persistence adapter; not distributed storage |
| `service.py` | EvidenceRegistry application facade | Ingests already-constructed records; does not crawl |
| `quality.py` | Metadata completeness assessment | Completeness is not credibility or scientific validity |
| `acquisition.py` | Bounded, allow-listed HTTP text fetcher | Not a crawler, parser, dataset downloader, or legal decision engine |
| `research.py` | Multi-topic/multi-source fetch coordination | Coordinates an injected fetcher; not synthesis or autonomous planning |
| `research_plan.py` | Immutable research-plan and topic contracts | Validates a proposed plan; does not execute it |

Observed test files:

- `tests/test_evidence_registry.py`
- `tests/test_acquisition.py`
- `tests/test_research.py`
- `tests/test_research_plan.py`

Observed documentation files include the master requirements, requirement traceability, evidence registry, multi-topic research, and research-plan contract documents.

## 3. Implemented capability: evidence domain model

File: `src/uri_core/models.py`

### 3.1 Evidence status types

The model defines three statuses:

- `metadata_only`
- `full_text`
- `structured_data`

### 3.2 EvidenceRecord fields

The immutable, slotted record includes:

- `source_url`
- `title`
- `retrieved_at`
- `status`
- `publisher`
- `author`
- `published_at`
- `license_name`
- `content`
- `metadata`

### 3.3 Validation behavior observed

- Source URL must be an absolute HTTP or HTTPS URL.
- Embedded URL username/password credentials are rejected.
- Title must not be empty.
- Retrieval timestamp must be timezone-aware.
- Publication timestamp, when present, must be timezone-aware.
- Full-text records must contain non-empty content.
- Content is rejected for statuses other than full-text.
- URL normalization lowercases scheme and host, removes fragments, supplies a root path when absent, and removes default HTTP/HTTPS ports while preserving path and query semantics.

### 3.4 Boundaries and risks

The record validates shape and selected invariants; it does not establish that a source is authoritative, that a license permits a particular use, or that content is scientifically correct. The metadata mapping is a mutable dictionary inside a frozen dataclass; callers should avoid mutating it after construction. A future hardening pass should decide whether to deep-freeze/copy metadata and validate field types more comprehensively.

## 4. Implemented capability: SQLite Evidence Store and Registry

Files: `src/uri_core/store.py`, `src/uri_core/service.py`

### 4.1 Storage behavior

The observed store:

- Creates an SQLite `evidence_records` table.
- Stores normalized and original source URLs, title, publisher, author, publication/retrieval timestamps, license label, status, content, and JSON metadata.
- Creates an index on retrieval timestamp.
- Uses parameterized SQL for writes and queries.
- Uses a unique constraint on normalized URL.
- Uses atomic `INSERT OR IGNORE` behavior so a duplicate does not overwrite the original record.
- Returns the existing record ID when a duplicate is encountered.
- Supports file-backed SQLite and a shared in-memory database connection anchor.

### 4.2 Registry API observed

`EvidenceRegistry` provides:

- `ingest(record)`
- `get(record_id)`
- `search(query="", status=None, limit=20, offset=0)`
- `count()`

The ingestion result reports the record ID and whether a new row was inserted.

### 4.3 Search behavior documented/implemented

- Searches indexed metadata including title, publisher, author, and source URL.
- Supports optional evidence-status filtering.
- Escapes user wildcard characters rather than treating them as arbitrary SQL wildcards.
- Uses bounded pagination; page size is restricted to 1–100 and offset cannot be negative.
- Uses stable ordering by retrieval time.

### 4.4 Limitations

- URL deduplication is conservative and exact after normalization; semantic duplicates, mirrors, DOI equivalence, and version relationships are not solved.
- SQLite is the initial local adapter, not a multi-user distributed database architecture.
- No backup, restore, retention, encryption-at-rest, migration, or multi-process load strategy is established in this slice.
- The store preserves license labels supplied by callers; it does not determine legal permissions.

## 5. Implemented capability: metadata completeness assessment

File: `src/uri_core/quality.py`

The function `assess_completeness(record)` reports:

- Integer completeness score.
- Present fields.
- Missing fields.
- An explicit interpretation warning.

The current score considers publisher, author, publication date, license label, and content where full text is expected. For non-full-text statuses, content is not counted as missing.

**Critical interpretation:** this is metadata completeness only. It is not a source-reliability score, peer-review check, truth score, scientific-quality score, or confidence estimate. A record can score highly while containing false claims.

## 6. Implemented capability: bounded HTTP text acquisition

File: `src/uri_core/acquisition.py`

### 6.1 Policy model

`SourcePolicy` requires explicit host allow-list and terms-reviewed host set. It also configures:

- Maximum response bytes.
- Request timeout.
- User-Agent.

The terms-reviewed host set must be a subset of allowed hosts. The implementation uses exact host membership rather than a wildcard permission.

### 6.2 Request safeguards observed/documented

- Accepts absolute HTTPS URLs only.
- Rejects embedded credentials.
- Rejects non-standard ports.
- Rejects hosts not allow-listed.
- Rejects hosts whose terms have not been marked reviewed.
- Uses a descriptive User-Agent.
- Applies a timeout and response-byte cap.
- Disables implicit redirects so redirect targets are not silently followed.
- Accepts only selected text media types: plain text, HTML, JSON, and XML.
- Returns structured outcomes rather than treating every failure as an exception.

### 6.3 Acquisition outcomes

The status enum includes:

- `success`
- `blocked`
- `rate_limited`
- `http_error`
- `too_large`
- `unsupported_content_type`
- `timeout`
- `network_error`
- `decode_error`

### 6.4 Security and operational boundaries

Fetched material is untrusted input. The fetcher does not execute it. The module documentation states that it does not crawl, parse scholarly formats, interpret robots.txt, determine legal permissions, download binary datasets, validate scientific claims, or automatically ingest fetched text into the registry.

No automatic retry strategy is claimed. Source-specific retries must respect published rate limits. Redirect targets require separate review and allow-listing.

Additional future security review should cover DNS rebinding/private-address protections, redirect edge cases, decompression/resource exhaustion, content sanitization, response-header handling, per-host rate limiting, and safe logging. These are not claimed as complete here.

## 7. Implemented capability: multi-topic research coordination

File: `src/uri_core/research.py`

### 7.1 Contract

`MultiTopicResearchRunner` accepts an injected fetcher exposing a callable `fetch(url)` method and a worker limit between 1 and 16.

Its input is a mapping of topic names to sequences of source URLs.

### 7.2 Behavior observed

- Validates non-empty topic names and source sequences.
- Rejects duplicate topic names ignoring case.
- Rejects empty or duplicate URLs within a topic.
- Deduplicates a URL shared by multiple topics for the current batch.
- Runs unique URL fetches with bounded thread concurrency.
- Preserves the caller's topic/source order in the returned results, regardless of completion order.
- Associates a shared URL outcome with each topic that requested it.
- Isolates a failed fetch as a structured network-error result so one source failure does not abort the entire batch.
- Requires the fetcher to return the expected acquisition result type.

### 7.3 Output

Each `TopicSourceResult` records the topic, original source URL, and acquisition outcome.

### 7.4 Boundaries

This is a coordination primitive. It does not discover sources, search the web, plan sub-questions, parse HTML/PDF/scientific datasets, extract claims, synthesize evidence, rank source credibility, write learning content, train models, or autonomously decide that a research task is complete. Network policy remains the responsibility of the injected fetcher.

## 8. Implemented capability: validated research-plan contract

Files: `src/uri_core/research_plan.py`, `tests/test_research_plan.py`, `docs/RESEARCH_PLAN.md`

### 8.1 ResearchTopic

Each topic includes:

- Non-empty topic name.
- One or more non-empty sub-questions.
- One or more candidate source URLs.

The contract rejects duplicate sub-questions ignoring case and duplicate source URL strings. Candidate URLs must be absolute HTTPS URLs, must not embed credentials, and must not use non-standard ports.

### 8.2 ResearchPlan

A plan includes:

- Non-empty research goal.
- Non-empty tuple of ResearchTopic objects.
- Unique topic names ignoring case.
- Bounded worker count from 1 to 16; booleans are not accepted as integers.

The `sources_by_topic()` method returns a fresh mapping suitable for the existing runner's input contract.

### 8.3 What this does not yet do

This is a validated data contract, not a natural-language planner, interactive research UI, source discovery engine, source approval mechanism, execution service, or autonomous agent. The plan contract and runner have not yet been shown as an integrated end-to-end service in this snapshot. Candidate URLs remain subject to the acquisition fetcher's independent allow-list and terms policy.

## 9. Existing test inventory

The repository contains four test modules:

| Test module | Scope indicated by module and implementation |
|---|---|
| `test_evidence_registry.py` | Evidence record validation, registry persistence, duplicate behavior, search and metadata handling |
| `test_acquisition.py` | Source policy and bounded HTTP transport behavior using test/fake transport paths |
| `test_research.py` | Multi-topic coordination, order, shared-source deduplication, failure isolation and invalid plans |
| `test_research_plan.py` | Research plan validation, required fields, duplicate values, URL restrictions, worker bounds and fresh mapping |

The presence of tests is not proof that they have passed on the current branch. The latest research-plan branch must have its own CI result inspected before its tests are marked verified. No test count or coverage percentage is asserted in this document because a fresh run and coverage report have not been established here.

## 10. CI and self-improvement workflow

The repository has GitHub Actions workflows, including Core CI and a self-improvement PR workflow. A previous workflow-hardening proposal on branch `uri/harden-self-improvement-workflow` introduced:

- Workflow-level read-only default permissions.
- A verification job limited to contents read.
- A separate PR-creation job with pull-request write permission.
- A verification matrix for Python 3.11, 3.12, and 3.13.
- Whitespace, compilation, dependency installation, and pytest checks before PR creation.
- No automatic merge, deployment, or direct push to main.

A previous PR (#2) was opened from that workflow-hardening branch. The Core CI run for its PR event showed `action_required`; therefore that particular run must not be described as a green CI result. A separate successful verification result from the self-improvement workflow does not erase a required/blocked Core CI check.

The current branch `uri/research-plan-contract` contains the research-plan implementation and traceability update. Its own CI must be checked separately. This document does not claim that PR #2 contains the research-plan work or that the research-plan branch has already passed CI.

## 11. Current requirement status

The master requirements confirm a broader product direction, including approachable research for different skill levels, multi-domain/multi-technology research, evidence synthesis, learning/knowledge creation, and user-friendly creation workflows.

Status must be read conservatively:

| Capability | Current status |
|---|---|
| Evidence record contract | Implemented in code; test/CI status must be tied to a specific run |
| SQLite evidence persistence and registry facade | Implemented in code |
| Metadata search and pagination | Implemented in code |
| Metadata completeness reporting | Implemented in code; not a credibility score |
| Bounded allow-listed HTTP text transport | Implemented in code; source policy remains operator-configured |
| Multi-topic source-fetch coordination | Implemented in code |
| Validated research-plan data contract | Implemented on `uri/research-plan-contract`; integration and CI pending |
| Research plan → runner end-to-end application service | Not yet demonstrated |
| Automatic source discovery and authoritative-source catalogue | Not implemented |
| Robots/terms/licensing enforcement engine | Not implemented as a complete enforcement system |
| HTML/PDF/DOI/arXiv/Crossref/PubMed/HEPData/NIST/NASA and other domain connectors | Not implemented as a connector suite |
| Full dataset download, checksums, resumable transfer and storage management | Not implemented |
| Scientific parsing and structured dataset adapters | Not implemented |
| Claim extraction and evidence synthesis | Not implemented |
| Contradiction detection, confidence calibration and source reliability scoring | Not implemented |
| Learning paths, knowledge graph, concept maps and reusable learning artifacts | Not implemented |
| Persistent project/user memory and retrieval policy | Not implemented |
| LLM/model provider abstraction and cost controls | Not implemented |
| Specialist agent orchestration and task delegation | Not implemented |
| Code generation, sandbox execution and repair loop | Not implemented |
| Creation workbench for new tools/languages/research artifacts | Not implemented |
| User-facing application/API/authentication | Not implemented |
| Distributed storage, backup, restore and retention operations | Not implemented |
| Security scanning, dependency governance and full threat model | Not implemented |
| Production deployment, monitoring and incident response | Not implemented |

## 12. Remaining engineering work — recommended order

The following is a build sequence, not a statement that these features already exist.

### Phase A — close and verify the current vertical slice

1. Inspect the exact current branch and workflow runs.
2. Run the complete suite on Python 3.11, 3.12 and 3.13.
3. Fix any test or packaging failure; do not weaken tests.
4. Integrate `ResearchPlan` with `MultiTopicResearchRunner` through a small application service.
5. Add end-to-end tests proving that a plan executes only through an independently configured, policy-enforcing fetcher.
6. Add tests for malformed plan types, malicious URL forms, fetcher failures, cancellation/timeouts, duplicate source sharing, and deterministic result mapping.
7. Update traceability with exact commit SHA and CI run URLs.

### Phase B — evidence normalization and synthesis

1. Define a normalized source-document model with stable IDs, versions and content hashes.
2. Add parser interfaces for HTML, plain text, JSON/XML and approved scholarly formats.
3. Add citation-span and claim-to-source linking.
4. Separate facts, calculations, hypotheses and generated interpretations.
5. Add contradiction detection and explicit unresolved-conflict records.
6. Add source-quality dimensions with transparent explanations; do not collapse them into an unsupported truth score.
7. Test citation integrity, source version changes, parser failures and conflicting evidence.

### Phase C — source connectors and lawful acquisition

1. Create a connector interface with per-source policy configuration.
2. Prioritize authoritative APIs and openly licensed sources.
3. Add source-specific terms/robots/rate-limit handling and provenance capture.
4. Add bounded retries, backoff, resumable downloads, checksums and storage quotas.
5. Distinguish metadata indexing, full text, and full dataset bytes in metrics and reports.
6. Record blocked, partial, failed, stale and duplicate acquisition outcomes.

### Phase D — knowledge and learning system

1. Build versioned knowledge objects linked to evidence.
2. Add searchable notes, glossary, learning paths and concept relationships.
3. Preserve provenance and uncertainty through summaries and derived artifacts.
4. Add memory scope, retention, deletion and export controls.
5. Evaluate retrieval quality, factual grounding, freshness and citation completeness.

### Phase E — model and agent orchestration

1. Define provider-neutral model interfaces and capability declarations.
2. Make local/cloud provider choice, cost, privacy and availability explicit.
3. Add task planner, specialist agents, shared task state and bounded delegation.
4. Treat retrieved content and tool output as untrusted input.
5. Require tool permissions, action budgets, timeouts, audit logs and human approval for sensitive actions.
6. Add reproducible evaluations and adversarial tests.

### Phase F — creation and controlled self-improvement

1. Define artifact specifications and acceptance tests before code generation.
2. Run generated code in an isolated, resource-limited environment.
3. Add static analysis, dependency scanning, unit/integration tests and regression checks.
4. Capture failures with root cause, patch, and retest evidence.
5. Produce reviewable PRs only after required checks pass.
6. Never auto-merge or deploy from an unreviewed generated change.

### Phase G — operations and product experience

1. Build a beginner-friendly and advanced-mode interface.
2. Add authentication, authorization, project isolation and auditability.
3. Add database migrations, backup/restore drills and retention policies.
4. Add metrics, tracing, structured logs, alerts and incident procedures.
5. Benchmark concurrency, memory, latency and cost before scaling.

## 13. Quality gates for declaring a capability complete

A capability should not be marked complete until all applicable gates pass:

- Requirement and acceptance criteria are explicit.
- Design and security boundaries are documented.
- Implementation has meaningful runtime behavior, not just types or placeholder methods.
- Positive, negative, boundary, failure-path and regression tests exist.
- Static checks and supported-version CI pass.
- Test output and run identifiers are retained.
- Provenance, privacy, licensing and permission behavior are verified where applicable.
- Known limitations and operational instructions are documented.
- The PR is reviewed; no unapproved direct merge or deployment occurs.

## 14. How to run the currently implemented package

From the repository root:

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

The project configuration targets Python 3.11 and later. CI is intended to exercise Python 3.11, 3.12 and 3.13. A local pass on one interpreter does not replace the full CI matrix.

## 15. Current honest summary

URI currently has a meaningful but early Python core: validated evidence records, SQLite-backed evidence storage and metadata search, a metadata completeness report, bounded allow-listed HTTP text acquisition, multi-topic fetch coordination, and a validated research-plan contract.

It does **not** yet have a complete autonomous research engine, full source connector ecosystem, evidence synthesis system, learning/memory platform, model/agent orchestration, code-generation sandbox, or user-facing creation product.

The next concrete engineering milestone is to integrate the research-plan contract with the existing runner, verify the complete path through the acquisition policy, run the full supported Python CI matrix, and update this document with exact passing evidence. Until then, the research-plan slice remains implemented but not fully verified.


## Addendum — research result persistence

Added `research_attempts` as an append-only SQLite ledger. Each run outcome
is retained with topic, URL, status, HTTP status, content type, bytes, detail,
timestamp, and optional evidence ID. Successful text is persisted as a
full-text evidence record; failed or blocked attempts remain visible without
being counted as acquired evidence. The attempt and evidence insert are
transactional. Repeated successful URLs retain each attempt while the evidence
registry keeps its existing first-record-wins URL deduplication.

New test module: `tests/test_research_persistence.py`. CI verification is
pending; no test pass is claimed in this document until Actions completes.


## Addendum — scholarly metadata discovery

Added provider-neutral scholarly discovery contracts and three API adapters:
Crossref Works, arXiv Atom, and Europe PMC REST. Europe PMC maps DOI/PMID/PMCID,
authors, journal, publication date, abstract, and provider-reported access/license
metadata when present. They return candidate metadata (DOI/arXiv
identifier, title, author, publisher/date where available, abstract for arXiv,
and license URL only when supplied by Crossref). Responses are bounded to 2 MB
and provider requests use configurable timeouts. Provider failures are isolated
and represented by provider-specific error markers.

Added `docs/SCHOLARLY_SOURCE_DISCOVERY.md` and
`tests/test_discovery.py`. These adapters do not download PDFs or datasets,
verify source claims, authorize reuse, or replace the independently configured
acquisition policy. Live provider behavior and CI for the current branch remain
unverified; no green CI claim is made.

## Addendum — source policy registry

Added a SQLite-backed source policy registry with explicit exact-host and action-scoped approvals, expiry, revocation, attribution obligations, a permission-basis record, and a separate provider-reported license claim. Missing, denied, expired, future-dated, or scope-mismatched decisions fail closed. Policy events are retained in an append-only history table. TextSourceFetcher can optionally enforce the registry before network activity; this integration is opt-in for backwards compatibility and must be made mandatory in production configuration. See docs/SOURCE_POLICY_REGISTRY.md and tests/test_source_policy.py.

This registry does not infer legal rights, scrape terms, or prove permission. Multi-user signed approvals, dual control, egress firewalling, live security review, and full production wiring remain outstanding. CI verification is pending for the latest source-policy changes until the exact head run completes.

## Addendum — OpenAlex metadata discovery

Added `OpenAlexProvider` for bounded Works metadata search. It maps OpenAlex IDs, DOI, title, authors, publication year, venue, open-access metadata, and provider-reported license claims. Optional API keys are sent as Bearer credentials, not embedded in URLs; optional contact email supports the polite pool. Selected rate-limit and Retry-After headers are retained as metadata. This is not a shared rate-budget scheduler, full-text downloader, license grant, or live-provider certification. CI run #84 passed on Python 3.11, 3.12, and 3.13 for the OpenAlex adapter/test head b7f2b57. Source-policy integration CI run #81 also passed on Python 3.11, 3.12, and 3.13.

### Source policy audit hardening

The policy registry now enforces append-only event history with SQLite triggers that reject event updates and deletes. A newer review for the same host supersedes the previous active decision, including when a new decision is DENIED; an older approval can no longer remain effective behind a newer denial. Regression tests cover both invariants. CI run #89 passed on Python 3.11, 3.12, and 3.13 for commit 3144c6a, including the immutable-history and supersession regressions.


## Addendum — PubMed E-utilities metadata adapter (implementation; CI pending)

Added `PubMedProvider` to `src/uri_core/discovery.py` and exported it from `uri_core`. It performs sequential ESearch and ESummary requests, maps PMID, title, authors, journal, publication date and DOI when supplied, and returns citation metadata only. It sends the configured `email` and `tool` parameters and supports an optional API key. It does not fetch abstracts, PMC full text, PDFs, or bulk baseline/update XML. Tests cover sequential calls, empty results, metadata mapping, credentials and API-key handling. A shared cross-process rate scheduler, live NCBI contract test, and full CI verification remain outstanding. NCBI's official E-utilities guidance requires the `tool` and `email` identifiers and documents 3 requests/second without a key and 10/second by default with a key; the connector deliberately does not assume that its own per-instance sequencing controls other URI workers.


## Addendum — shared scholarly provider rate scheduling (implementation; CI pending)

Added `SQLiteRateLimiter`, which atomically reserves per-provider request slots in a file-backed SQLite database using `BEGIN IMMEDIATE`. Multiple workers coordinate when configured with the same database file. All five scholarly adapters accept an optional `rate_limiter` and reserve a slot before each outbound request; PubMed reserves separately for ESearch and ESummary. Intervals are explicitly operator-supplied from current provider policy; no quotas are hard-coded. Tests cover sequential reservations across separate limiter instances, independent provider budgets, invalid configuration, missing providers, zero intervals, public export, PubMed's two-request integration, and rejection of an invalid limiter before network access.

This is proactive pacing, not a complete quota/retry manager. Shared Retry-After cooldown, 429 retry scheduling, provider credit budgets, pagination, live provider validation, and production-wide mandatory injection remain outstanding. A shared SQLite file must have locking semantics suitable for the deployment; arbitrary network filesystems are not assumed safe. CI for this change is pending.


## Addendum — Head Agent, persistent agent memory, scoped tools, sandbox, and evidence synthesis (2026-12-20)

**Current implementation branch:** `uri/head-agent-orchestration-v1`  
**PR:** #9 (open draft; not merged)  
**Exact-head CI:** run 50600937252 passed 284 tests on each of Python 3.11, 3.12, and 3.13.

Implemented and tested in this branch:

- HeadAgent with structured planner injection, specialist selection/delegation, sequential dependency-aware task graph, cycle/missing-dependency rejection, failed-dependency propagation, output verification, health inspection and maintenance planning.
- StructuredAgentCreator and AgentFactory for model-designed specialists with arbitrary capability names. Model-generated specifications cannot register executable code or grant tools outside the trusted catalogue.
- OpenAI Responses API adapter for strict structured output, server-side environment credentials, redirect refusal, bounded request/response and timeout, and refusal/incomplete-response handling. A deployment must supply its model ID and API key; no key is stored in the repository.
- SQLite-backed agent registry and schema migrations, persisted agent definitions, task counters and audit events. Restarted agents remain disabled until their runtime executor is explicitly rebound.
- Versioned per-agent/global memory with provenance, trust labels, expiry, default exclusion of untrusted entries, append-only revisions and tombstones.
- Exact-name ToolRegistry with per-agent allow-lists, input/output validators, invocation failure audit and high-impact action approvals.
- HealthMonitor and HeadAgent maintenance planning. No automatic scheduled health checks or background repair loop is claimed.
- Digest-pinned, opt-in DockerSandboxRunner with no network, non-root execution, dropped capabilities, read-only container root, bounded CPU/memory/PIDs/tmpfs/time/output, symlink rejection and explicit artifact-promotion approval. Hardened/rootless host configuration and adversarial escape testing remain deployment requirements.
- SQLite agent-store atomic backup and integrity verification.
- Evidence schema migration v2 with immutable evidence versions, SHA-256 snapshot fingerprints and legacy v1 backfill.
- Evidence schema migration v3 with claim records, exact evidence-version citations/quote spans, verification decisions and contradiction links. Verification labels are recorded decisions, not automatic proof of truth.
- Master requirements now preserve open-ended research/creation capability and include Head Agent, capability breadth, evidence revision, claim citation, and language-creation requirements.

Not yet implemented or not verified:

- Parallel multi-agent scheduling, restartable DAG scheduling, worker leases/heartbeats/fencing, run-level summaries, background recovery service and automatic retry orchestration. Durable task records, idempotency checks, cancellation, explicit safe resume and HeadAgent restart recovery are now implemented in the follow-on task-engine increments.
- Multi-tenant encrypted memory, distributed agent registry, signed agent identities, short-lived delegated credentials and full credential revocation.
- Live model integration with a configured deployment key/model, provider routing/fallback, measured quality/cost evaluation and budget enforcement.
- Automatic self-repair/upgrade pipeline that connects sandbox validation to protected repository promotion, rollback and release.
- Scheduled health monitoring, alerts, off-site encrypted backups and restore drills.
- Semantic claim entailment, source-independence evaluation, automatic contradiction discovery, vector/hybrid retrieval and reranking.
- Executable Language Creator/compiler/interpreter workbench, advanced scientific formats, full connector catalogue, and full operational release/security/performance gates.

A green unit/CI suite is evidence for the implemented slice only; it does not establish that URI as a whole is complete or defect-free.


### URI Research Plan DSL v0.1 — executable first language slice

Added `src/uri_core/language_dsl.py` with lexer, bounded tokenizer, source-positioned diagnostics, JSON string literals, comments, topic/question/source declarations, validated ResearchPlan compilation and `execute_research_plan_dsl` integration with an injected policy-aware ResearchPlanRunner. Tests cover valid plans, escapes, malformed syntax, invalid URLs, missing fields, resource limits and safe execution through the injected fetcher. This is a declarative research-plan DSL, not a general-purpose programming language, compiler, VM, or user-defined grammar generator; REQ-LANG-001..014 remain in progress beyond this first slice.


---

## Current PR #9 branch addendum — 2026-12-20

This addendum supersedes the stale snapshot metadata at the top of this document for the active PR branch. The older sections remain historical context and must not be used as a complete inventory of the current branch.

**Active branch:** `uri/head-agent-orchestration-v1`  
**PR:** #9 (draft, open, not merged)  
**Current work:** durable task-run ledger, schema migration v3 and recovery primitives.

### Newly implemented in this increment

- SQLite schema migration v3 adds `agent_task_runs` with durable run/task identity, optional idempotency key, agent ownership, goal/capability/action class, dependencies, lifecycle state, attempt count/limit, bounded JSON output, error, cancellation flag and timestamps.
- Compare-and-set task state transitions reject stale or illegal transitions.
- Idempotency keys return an existing task only when immutable request fields match; conflicting reuse is rejected.
- Crash recovery marks running tasks `interrupted`; it does not automatically replay them.
- Explicit resume is bounded by attempt count and denies external-side-effect/destructive action classes.
- Cancellation requests are persisted; pending tasks become cancelled, while running tasks are marked for cooperative cancellation.
- New regression suite: `tests/test_task_run_store.py`.

### Remaining in this task-engine phase

- **HeadAgent integration now added:** every execution run persists task records before work starts, transitions them through running/succeeded/failed/blocked, and returns run/task record IDs in AgentResult. Regression tests cover success, missing specialist failure, dependency blocking and approval denial. Exact-head GitHub Actions run 50603228362 passed: 306/306 on Python 3.11, 3.12 and 3.13 (commit `09aa0abcd79d6bc57d54b580c0dfba5340beac6a`).
- Running-task cancellation is persisted and a cooperative `TaskCancellationToken` is passed to HeadAgent executors; workers must call `raise_if_cancelled()` at safe interruption points. Regression coverage verifies cancellation persistence, final state, and no failed-task counter increment.
- Task dependencies are persisted, but restartable DAG scheduling and parallel workers are not implemented.
- The retry budget is recorded/enforced by the store; no automatic retry policy is enabled.
- Cross-process worker leases, heartbeats, stale-worker fencing and distributed locking are not implemented.
- Exact-head CI passed on Python 3.11/3.12/3.13: 306/306 each (run 50603228362; commit `09aa0abcd79d6bc57d54b580c0dfba5340beac6a`).


### Durable task recovery — follow-on increment

- Agent schema v4 adds `context_json`; task records now retain the original validated executor context and include it in idempotency identity.
- `HeadAgent.resume_task(task_run_id)` explicitly requeues an eligible interrupted/failed/blocked task, checks that every dependency has succeeded, restores the original goal/capability/action/context, binds a ready specialist, and executes with cooperative cancellation and output verification.
- Unsafe system-modifying, external-side-effect and destructive tasks are not automatically resumed.
- Restart recovery regression test proves the original context is restored and the task completes as attempt 2.
- Exact-head CI run 50603420589: 308/308 passed on Python 3.11, 3.12 and 3.13.

Still open: parallel DAG execution, worker leases/heartbeats/fencing, run-level summary API, persistent scheduler service, automatic retry policy, and distributed recovery.


## Addendum — fenced worker queue and bounded retries (2026-12-20)

Implemented on the active PR branch:
- Agent-store migration v5 adds worker owner, lease expiry, heartbeat, monotonically increasing fencing token, retry schedule and last error class.
- SQLiteWorkerQueue claims READ/RESEARCH tasks atomically with BEGIN IMMEDIATE and increments fencing tokens.
- DAG dependencies are checked before claim; known terminal dependency failures are reconciled into durable blocked states.
- Heartbeat and completion require current owner, fencing token and unexpired lease.
- Expired leases requeue only READ/RESEARCH tasks within the attempt budget; other action classes remain interrupted for explicit reconciliation.
- Bounded exponential retry with optional jitter is limited to explicit transient failure classes and safe action classes.
- PersistentWorker provides run_once/run_forever polling and heartbeat renewal.

Boundary: this is multi-process, single-host SQLite queueing with local filesystem locking. It is NOT multi-host distributed coordination and is not certified for network filesystems/high-throughput deployment. Fencing protects a downstream side-effect sink only when that sink independently validates the token. Automatic execution remains limited to READ/RESEARCH actions. Multi-host PostgreSQL/Temporal integration, durable service deployment, failover and fault-injection acceptance remain open.

Exact-head CI verification is pending for this addendum.


## Addendum — provider routing and semantic evidence assessment (2026-12-20)

- Added provider-neutral ModelRoute/ModelRouter for explicit capability/data-class route policy, priority ordering, transient-only fallback, per-route in-memory circuit breakers and last-success route tracking.
- OpenAI adapter now marks HTTP 429/5xx and transport failures as retryable; refusals, malformed output and non-retryable HTTP responses do not trigger provider failover.
- HeadAgent runtime accepts an explicitly injected model_complete callable so planner and specialist-creator requests can use the configured router. Existing OpenAI adapter remains the default.
- Added SemanticClaimVerifier over immutable evidence-version citations and exact quote spans. It asks a structured judge for supports/contradicts/insufficient, validates referenced link IDs, and requires multiple hostnames before semantic assessment.
- Crucial boundary: every model semantic assessment is recorded as NEEDS_REVIEW; it cannot automatically mark a claim scientifically verified. Hostname diversity is not proof of publisher or research independence.
- Model routing circuit state is in-memory. Additional provider adapters, live provider contract tests, cost/token budgets, latency-aware routing, multi-process circuit state and privacy/regional compliance tests remain open.
- Semantic evaluator is an injected judge adapter; no model training or scientific truth certification is claimed. Human review and source-independence checks remain mandatory.
- Exact-head CI for these additions is pending.


## Addendum — governed repair and production acceptance (2026-12-20)

- Added SelfRepairPipeline: checkpoint copy plus SHA-256 manifest, symlink/path validation, bounded workspace size, sequential digest-pinned sandbox commands, explicit approval callback, promotion callback, rollback callback, and explicit rollback-unavailable/failed states. Original workspace is not mutated.
- Added ProductionAcceptance: runtime health, agent database integrity, backup/restore, isolated worker lease/heartbeat/fencing smoke test on restored copy, evidence database integrity, model route configuration, and required live-model/sandbox probes. Missing probes are skipped and make release_eligible false.
- CI now includes compileall, pip consistency, Ruff correctness checks and pip-audit dependency scanning. Exact-head verification pending.
- This is a gated candidate pipeline and preflight report, not an autonomous deployer. Protected branch merge, target cloud provisioning, real production rollback, multi-host fault injection, load/performance, penetration testing and infrastructure-specific acceptance remain open.


## Addendum — PostgreSQL multi-host backend (2026-12-20)

- Added optional `PostgresWorkerQueue` using psycopg v3, PostgreSQL transactions and `FOR UPDATE SKIP LOCKED` for cross-host claims.
- PostgreSQL task table includes idempotency, DAG dependencies, owner, expiry, heartbeat, monotonically increasing fencing token, retry budget/schedule and append-only worker event log.
- Claim, heartbeat, completion, retry/failure, dependency reconciliation and lease reaping are database-transactional.
- Existing `PersistentWorker` lifecycle can use the PostgreSQL queue as a shared multi-host coordination backend.
- Added optional `postgres` dependency extra and dedicated GitHub Actions PostgreSQL service integration job.
- Automatic claims/replays remain READ/RESEARCH only. Production database provisioning, TLS/secret management, failover/partition testing, external side-effect fencing and load/latency SLO acceptance remain environment-dependent.
- Exact-head CI and PostgreSQL service integration are pending.


## Addendum — native Gemini adapter (2026-12-20)

- Added Gemini GenerateContent structured JSON adapter using fixed HTTPS endpoint, explicit environment credential, bounded request/response size and timeout.
- HTTP 429/5xx and transport failures are retryable; safety/recitation blocks and malformed structured output are non-retryable, so the router does not route around safety controls.
- ModelRouter can combine GeminiGenerateContentClient with OpenAIResponsesClient under explicit capability/data-class route policy and transient-only fallback.
- Adapter tests use mocked HTTP responses. Live Gemini/OpenAI contract tests, cost/latency budgets, streaming/tool session routing, persistent circuit state and regional compliance acceptance remain open.


## Addendum — run-level DAG recovery API (2026-12-20)

- PostgreSQL backend now exposes run-scoped `recover_run(run_id)` and `summarize_run(run_id)`.
- Recovery reaps expired safe leases for that run, requeues only READ/RESEARCH tasks within attempt budget, blocks descendants of failed/interrupted parents, and returns state counts.
- Unsafe or exhausted work is quarantined as interrupted; a run reports succeeded only when all persisted tasks succeeded.
- PostgreSQL integration tests cover safe parent recovery followed by dependent-child completion and unsafe parent quarantine with blocked descendant.
