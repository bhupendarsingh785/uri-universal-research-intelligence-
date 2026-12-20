# URI Master Architecture & End-to-End Execution Roadmap

**Document type:** Architecture baseline, dependency map, risk register, phased delivery plan
**Status:** Proposed engineering baseline; implementation status is tracked separately.
**Applies to:** URI (Universal Research Intelligence), not ASTRA or Toonistaan.
**Change policy:** Additive, backwards-compatible by default. Any breaking change requires an explicit migration plan and approval.
**Verification rule:** No phase is complete merely because code exists. Each phase must satisfy its exit gate and have linked CI/integration evidence.

---

## 1. Product objective

URI is a user-controlled research and creation platform. It should accept a goal in plain language, decompose it into research questions, discover permitted sources, collect and preserve evidence, evaluate source and data quality, synthesize claims with traceable citations and uncertainty, build durable knowledge, and help create inspectable outputs such as software, domain-specific languages, experiments, and learning artifacts.

URI is not defined as a web crawler, a bulk downloader, a chatbot wrapper, or an automatically self-training model. Data acquisition, retrieval, model inference, evaluation, and model training are distinct operations with separate controls and evidence.

## 2. System-wide invariants

1. **Evidence before claims:** Every factual synthesis claim must link to one or more evidence records or be labeled as an inference, calculation, hypothesis, or unsupported proposal.
2. **Provenance preservation:** Preserve provider/source identity, canonical and observed URL, identifiers, timestamps, retrieval method, content hash, license/terms evidence, and transformation lineage.
3. **No permission by discovery:** A discovered URL or provider-reported open-access flag never grants permission to download, store, transform, redistribute, or train on content.
4. **Safe network boundary:** Acquisition must enforce scheme/host policy, DNS/IP safety, redirect policy, response limits, content-type policy, timeouts, rate limits, and source-specific terms.
5. **No false completeness:** Metadata-only, abstract-only, full text, structured dataset, failed, blocked, partial, and quarantined states must remain distinguishable.
6. **No false training claim:** Indexing, embeddings, retrieval, feedback, fine-tuning, and pretraining must be separately named, measured, consented/authorized, and evaluated.
7. **User control:** The user controls goals, connectors, credentials, budgets, retention, exports, execution, sharing, and destructive actions.
8. **Least privilege:** Agents and tools receive only the minimum permissions required for a bounded task.
9. **Reproducibility:** Store plan version, connector version, configuration, prompt/model version where applicable, source snapshots/hashes, and evaluation artifacts.
10. **Failure visibility:** Failures, retries, rate limits, policy denials, and partial results are first-class task outcomes.
11. **No hidden weakening:** Never skip, delete, or relax tests solely to achieve green CI.
12. **No universal support claims:** A domain or connector is supported only after its contract, policy, tests, and operational behavior are implemented and verified.

## 3. Target architecture and dependency map

The architecture is a layered system. Dependencies flow downward through explicit contracts; no provider adapter should call an agent or bypass policy.

```mermaid
flowchart TB
  U[User / UI / API] --> IAM[Identity, roles, consent, approvals]
  IAM --> ORCH[Task Orchestrator]
  ORCH --> PLAN[Goal & Research Planner]
  PLAN --> DISC[Source Discovery]
  DISC --> CATALOG[Source Registry & Policy Catalogue]
  CATALOG --> ACQ[Policy-Enforced Acquisition Gateway]
  ACQ --> PARSE[Format Parsers & Extractors]
  PARSE --> QUAR[Validation, Malware/Content Safety, Quarantine]
  QUAR --> EVID[Evidence Registry & Immutable Provenance]
  EVID --> STORE[(Metadata DB + Object Storage)]
  EVID --> INDEX[Lexical / Vector / Structured Indexes]
  INDEX --> RET[Hybrid Retrieval & Reranking]
  RET --> SYN[Claim Extraction & Evidence Synthesis]
  SYN --> VERIFY[Claim Verification, Conflict & Uncertainty]
  VERIFY --> KNOW[Knowledge Graph & Versioned Memory]
  KNOW --> LEARN[Learning Paths & Knowledge Artifacts]
  KNOW --> CREATE[Creation Workbench / Code & DSL Builder]
  CREATE --> SANDBOX[Isolated Build / Test / Execution]
  SANDBOX --> ART[Versioned Artifacts & Exports]
  ORCH --> AGENTS[Permissioned Specialist Agents]
  AGENTS --> ORCH
  IAM --> AUDIT[Audit, Budget, Telemetry & Policy Logs]
  ORCH --> AUDIT
  ACQ --> AUDIT
  SYN --> AUDIT
  SANDBOX --> AUDIT
```

### Layer contracts

| Layer | Responsibility | Must never do |
|---|---|---|
| Experience/API | User goal, status, review, export, controls | Hide policy failures or imply unsupported capabilities |
| Identity & approvals | Authentication, authorization, consent, approval gates | Share broad credentials with agents |
| Orchestrator | State machine, checkpoints, cancellation, idempotency | Execute arbitrary retrieved instructions |
| Planner | Break goals into topics, questions, acceptance criteria and budgets | Invent sources or claim research is complete |
| Discovery | Search explicitly configured providers and normalize candidate metadata | Treat candidates as approved acquisition targets |
| Source registry/policy | Connector identity, host, terms, license evidence, rate policy, review state | Infer legal permission from an OA badge alone |
| Acquisition gateway | Controlled transport with SSRF, redirect, DNS/IP and quota controls | Fetch arbitrary URLs or follow unvalidated redirects |
| Parsers | Safe parsing for HTML, PDF, XML, JSON, CSV, scientific formats | Execute embedded scripts/macros or silently discard provenance |
| Validation/quarantine | Schema, size, encoding, malware and quality checks | Promote invalid data into trusted evidence |
| Evidence registry | Immutable provenance, content hashes, versions and status | Overwrite history or conflate metadata and full content |
| Storage/index | Durable metadata, object blobs, lexical/vector/structured indexes | Make indexes the sole source of truth |
| Retrieval | Hybrid search, filters, reranking and citations | Return uncited claims as source-backed |
| Synthesis/verification | Claims, citations, conflicts, uncertainty, evidence gaps | Convert model confidence into source truth |
| Knowledge/memory | Versioned entities, relations, decisions and task continuity | Silently overwrite user-approved facts |
| Learning/creation | Editable learning and creation outputs | Call generated work validated before tests |
| Sandbox | Isolated, resource-limited build/test/run | Access secrets or host resources by default |
| Observability/governance | Audit, metrics, cost, budgets, incidents, retention | Log secrets or sensitive raw content unnecessarily |

## 4. End-to-end research lifecycle

1. Receive user goal and constraints.
2. Clarify only blocking ambiguity; preserve user-specified scope and budget.
3. Produce a versioned plan: topics, sub-questions, source classes, exclusions, expected outputs, time/byte/request limits, and acceptance criteria.
4. Discover candidates through selected providers.
5. Normalize identifiers and deduplicate candidates without discarding source-specific provenance.
6. Resolve source policy: host review, terms, license evidence, allowed actions, rate limit, data category, retention and redistribution constraints.
7. Present/record source review where required; denied candidates remain visible but are not fetched.
8. Acquire metadata, abstract, full text or structured data only under the approved policy.
9. Record each attempt, including blocked, partial, rate-limited, malformed and failed results.
10. Parse in a resource-limited environment; quarantine malformed or unsafe content.
11. Validate schema, hashes, encoding, format, provenance, timestamps, and content state.
12. Store immutable raw snapshot when permitted, plus derived normalized representation and transformation lineage.
13. Index lexical, vector and structured fields separately with index versioning.
14. Retrieve evidence for each sub-question with freshness, source filters and diversity constraints.
15. Extract atomic claims and attach precise evidence spans/citations.
16. Verify entailment, source quality, date relevance, independence, contradictions and missing evidence.
17. Produce synthesis with sourced facts, calculations, hypotheses, model suggestions and uncertainty explicitly separated.
18. Convert validated knowledge into learning/creation artifacts.
19. Run artifact-specific tests, evaluations, security checks and human review gates.
20. Export results with citations, manifest, provenance, versions, limitations and reproducible run report.
21. Retain, expire, correct or delete data according to user controls and applicable policy.

## 5. Connector strategy and source catalogue

Connectors are separate adapters implementing a common contract. Each adapter declares: stable provider ID, supported entities/formats, query semantics, pagination, authentication, rate limits, retry guidance, terms/license metadata, data freshness, maximum response sizes, provenance mapping, and test fixtures.

| Source family | Candidate connector | Initial scope | Later scope / gate |
|---|---|---|---|
| Scholarly metadata | Crossref | Works metadata, DOI, authors, dates, publisher, license links | Reference graph, updates, rate/backoff tests |
| Preprints | arXiv | Atom metadata and abstract | PDF only after terms and parser policy |
| Life sciences | Europe PMC | Search metadata, identifiers, abstract, OA/license fields | Full-text XML only for verified permitted items |
| Scholarly graph | OpenAlex | Works/authors/institutions/topics and citation links | Cursor pagination, API-key budget, cache, snapshots |
| Biomedical index | PubMed E-utilities | Search/fetch metadata, IDs, abstracts | NCBI usage policies, registered tool identity/contact, API key/email, citation links; current guidance is 3 requests/sec without a key and 10/sec with a key by default |
| Physics data | HEPData | Record metadata, tables, YAML/JSON/CSV/ROOT where offered | Schema validation, version and DOI snapshots |
| Physics literature/data | CERN Open Data / INSPIRE | Catalogue and record metadata | Large files only with checksums, quotas and licenses |
| Standards/constants | NIST/CODATA | Versioned constants and reference data | Preserve release/version and units/uncertainty |
| Astronomy | NASA ADS / MAST / Gaia archives | Catalog metadata and query results | MAST has distinct public/protected-data authorization paths; bulk products only with explicit quota and archive rules |
| Materials science | Materials Project | API-backed materials metadata/structures | API key management, rate policy, format validation |
| General datasets | Hugging Face / Zenodo / Dataverse / institutional repositories | Dataset metadata, version, license and files manifest | Download only after per-file rights and checksum checks |
| Software | GitHub / package registries | Repository/package metadata, releases, license files | Source acquisition and execution in sandbox only |

**Current verified connector scope:** Crossref, arXiv and Europe PMC metadata discovery code is present. The table above is a target catalogue, not a claim that the remaining connectors exist.

### Research references reviewed

- OpenAlex API reference and authentication/rate limits: https://help.openalex.org/api/ and https://help.openalex.org/api/authentication/
- OpenAlex paging: https://help.openalex.org/api/paging/
- Crossref access and etiquette: https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/
- Europe PMC REST overview: https://europepmc.org/RestfulWebService
- Materials Project API getting started: https://docs.materialsproject.org/downloading-data/using-the-api/getting-started
- OWASP SSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

**Research findings that affect implementation:** OpenAlex changed its authentication and rate-budget model in 2026: the old polite-pool guidance is obsolete, and cursor paging beyond the first page requires a free API key. NCBI documents a 3 requests/second default without an API key and 10 requests/second with a key by default, plus registered software identity/contact expectations for blocked clients. NASA's general API key defaults are 1,000 requests/hour but service-specific limits can differ. MAST public and protected data have different authorization requirements. These are connector configuration inputs, not global URI defaults.\n\nConnector policies must be rechecked against current primary documentation before implementation. API limits and terms change; do not hard-code a rate limit based on an old article.

## 6. Data model and storage plan

Canonical entities (versioned and migration-managed):

- ResearchTask, ResearchPlan, PlanRevision, Topic, ResearchQuestion, AcceptanceCriterion
- Provider, ConnectorVersion, SourceCandidate, SourcePolicyDecision, LicenseEvidence
- AcquisitionAttempt, RawResource, EvidenceRecord, EvidenceVersion, ContentHash, TransformationRun
- ParseResult, ValidationResult, QuarantineRecord, DatasetManifest, DatasetFile
- IndexBuild, RetrievalRun, Citation, EvidenceSpan
- Claim, ClaimEvidenceLink, Conflict, UncertaintyAssessment, SynthesisReport
- KnowledgeEntity, KnowledgeRelation, MemoryFact, DecisionRecord
- AgentRun, ToolInvocation, Approval, AuditEvent, BudgetLedger
- Artifact, ArtifactVersion, TestRun, EvaluationRun, ExportManifest

Storage boundaries:
- Relational DB: task state, provenance, policy decisions, attempts, evidence metadata, claims, citations, audit.
- Object storage: permitted raw documents, dataset files, parser outputs, generated artifacts, checksums.
- Search: lexical index for exact terms and identifiers.
- Vector index: embeddings with model/version metadata and source ACL filtering.
- Graph: entities and relations with evidence links; initially can be relational until graph scale warrants a separate engine.
- Cache: provider responses with TTL, ETag/Last-Modified where supported; cache must not override source revocation or policy changes.
- Backup: encrypted, tested restore, retention and deletion propagation.

Do not introduce multiple databases or distributed infrastructure before measured scale requires them. Begin with SQLite for local/dev and define a tested migration path to PostgreSQL/object storage when multi-user or scale requirements justify it.

## 7. Security, privacy, and governance threat model

Threats to test explicitly:
- SSRF, private/link-local/loopback IP access, DNS rebinding, IPv4/IPv6 alternate encodings, URL parser disagreement, userinfo, nonstandard ports, redirect escape.
- Malicious HTML/XML/PDF/archives, XML entity expansion, zip bombs, decompression bombs, oversized pages, parser CPU/memory exhaustion.
- Prompt injection and instruction smuggling in retrieved documents, tool outputs, code comments and datasets.
- Credential leakage through URLs, exceptions, logs, traces, artifacts, prompts or generated code.
- Cross-tenant data leakage in search, vector retrieval, memory and caches.
- License/terms violations, retention violations, personal/sensitive data collection and unauthorized redistribution/training.
- Dependency compromise, supply-chain attacks, unsafe build scripts and sandbox escape.
- Cost exhaustion, API abuse, infinite retries, queue starvation and unbounded agent loops.
- Corrupted indexes, partial writes, duplicate races, migration failures, backup restore failures.

Required controls:
- Exact host allowlists and source-specific policies; resolve and validate destination IPs at connection time; block private/reserved/link-local/loopback/multicast ranges; revalidate redirects and DNS changes.
- HTTPS-only by default, strict ports, no embedded credentials, bounded headers/body/time/redirects; explicit content-type and archive expansion quotas.
- No executing fetched content. Parse untrusted input in constrained processes with resource ceilings.
- Treat retrieved content as data, not instructions; isolate tool permissions and use structured contracts.
- Secrets in managed environment/secret store, never source control; redact structured logs.
- Tenant/user access checks at query time and index filtering; separate credentials and storage namespaces.
- License evidence and allowed-use decisions are explicit, versioned, reviewable and revocable.
- Agent budget, step, tool, time and retry caps; approvals for destructive/external actions.
- SBOM/dependency scanning, secret scanning, static analysis, vulnerability triage, pinned dependencies where appropriate.
- Backup/restore drills, deletion propagation, incident and audit trails.

## 8. Reliability, operations and observability

- Task state machine: queued, planning, discovering, awaiting_review, acquiring, parsing, validating, indexing, synthesizing, verifying, completed, partial, blocked, failed, cancelled.
- Idempotency keys for task creation and acquisition; deduplication at provider ID, canonical DOI/PMID/PMCID and content hash layers.
- Retry only transient, idempotent failures; exponential backoff with jitter and Retry-After; circuit breaker and per-provider concurrency budget.
- No retry for policy denial, invalid request, unsupported format, or permanent permission errors.
- Checkpoint long tasks and support safe resume/cancel.
- Metrics: requests, bytes, records, usable documents, parse failures, policy denials, rate limits, latency, queue depth, cost, cache hit rate, duplicate rate, citation coverage, unsupported-claim rate, evaluation score.
- Structured logs and traces include correlation IDs, connector/version, task/plan IDs and redacted outcomes.
- Alert on provider failure spikes, budget thresholds, storage pressure, security anomalies, backup failures and CI regressions.

## 9. Testing and verification strategy

Every capability requires tests at multiple levels:

1. Unit: validators, normalization, parsers, scoring, date/time, schema conversion.
2. Contract: each connector's request/response mapping, pagination, headers, auth, rate limits and errors.
3. Integration: database transactions, object store, index rebuild, connector plus policy gateway.
4. End-to-end: user goal → plan → discover → review → acquire → evidence → cite → report/export.
5. Regression: every fixed defect gets a stable reproduction test.
6. Security: SSRF/DNS/redirect, malformed inputs, prompt injection, secrets, tenant isolation, sandbox boundaries.
7. Resilience: timeouts, 429/5xx, partial reads, interrupted writes, retries, cancellation, restart/resume.
8. Performance: bounded concurrency, large documents, indexing throughput, retrieval latency, memory and CPU.
9. Evaluation: citation precision/recall, claim entailment, contradiction recall, abstention calibration, freshness, source diversity, task completion.
10. Release: clean install, migration/rollback, backup restore, SBOM/security scan, supported Python matrix.

Test policy:
- Use deterministic mocked fixtures for normal CI; never depend on public APIs for every pull request.
- Run scheduled, rate-limited live contract smoke tests separately, with no full-text download by default.
- Keep sanitized fixture provenance and refresh fixtures intentionally.
- Publish test counts, skipped tests, environment, commit SHA, and run URL.
- A failed matrix blocks verification; diagnose and fix root cause before progressing.
- Test coverage percentage is a signal, not the sole acceptance criterion.

## 10. Phased delivery plan and exit gates

### Phase 0 — Baseline audit and architecture freeze
- Inventory every current module, public API, requirement, test, dependency and security boundary.
- Identify stale docs, contradictory status statements, hidden assumptions and duplicate responsibilities.
- Define stable contracts, data lifecycle and migration policy.
- Deliver architecture, traceability, risk register and prioritized backlog.
- Exit: baseline signed off in repository docs; every existing capability classified as implemented/unverified/verified/not implemented.

### Phase 1 — Evidence core hardening
- Harden EvidenceRecord validation, immutable versioning, content hashes, transaction boundaries, concurrency and migration.
- Improve attempt ledger, idempotency and partial/failure semantics.
- Add structured audit and source policy decision records.
- Exit: corruption/restart/concurrency/duplicate tests and migration tests pass.

### Phase 2 — Acquisition security gateway
- Implement DNS/IP-aware SSRF protection, redirect revalidation, host/port policy, response quotas, rate limiting and source policy.
- Add robots/terms/license review workflow without treating robots as license permission.
- Add safe parser execution boundary.
- Exit: adversarial SSRF/redirect/DNS and quota test suite passes.

### Phase 3 — Connector framework and source registry
- Formalize provider contract, provider health, pagination, cache, rate budgets, schema versions and connector policy.
- Keep Crossref/arXiv/Europe PMC; add OpenAlex and PubMed after documented API review; then source-specific scientific connectors.
- Exit: every connector passes shared contract tests and live smoke test; source catalogue records terms and limits.

### Phase 4 — Format and dataset ingestion
- HTML, PDF, XML, JSON, CSV, TSV, ZIP and scientific structured formats by separate parser adapters.
- Manifest, checksums, resumable downloads, per-file permission checks, quarantine and resource caps.
- Exit: representative format fixtures, malformed/oversized/zip-bomb tests and reproducibility checks pass.

### Phase 5 — Search, retrieval and indexing
- Lexical search, exact identifier lookup, filters, vector retrieval, hybrid fusion, reranking, ACL filters, index versioning and rebuild.
- Embedding provider interface with model/version tracking and no implicit training claims.
- Exit: retrieval benchmark and citation-source mapping meet documented acceptance thresholds.

### Phase 6 — Evidence synthesis and verification
- Atomic claim extraction, span-level citations, source independence, temporal freshness, contradictions, uncertainty and evidence gaps.
- Citation entailment evaluation and abstention behavior.
- Exit: curated benchmark demonstrates measurable citation quality; unsupported claims are surfaced.

### Phase 7 — Knowledge graph and persistent memory
- Entity resolution, typed relations, provenance on every edge, versioned memory, correction/deletion and task continuity.
- Exit: replay, conflict resolution, retention, export and deletion tests pass.

### Phase 8 — Learning and creation workbench
- Research-to-learning artifacts, concept maps, glossaries, tutorials and editable technical outputs.
- Code/DSL builder with parser/validator, examples, negative tests and reproducible builds.
- Exit: at least one complete user-facing research-to-learning and research-to-creation journey passes end-to-end.

### Phase 9 — Agents and controlled orchestration
- Specialist agents with explicit contracts, scoped tools, budgets, timeouts, step limits, checkpoints and approval gates.
- Red-team prompt injection and tool misuse scenarios.
- Exit: recovery, permission, audit and adversarial evaluations pass.

### Phase 10 — Product interface, deployment and operations
- Authentication, roles, user workspace, source review, task dashboard, evidence browser, artifact editor, export, monitoring, backup/restore and release pipeline.
- Exit: clean deployment, restore drill, security review, accessibility and operational runbook pass.

### Phase 11 — Model training/fine-tuning (separate optional program)
- Only after lawful dataset rights, provenance, consent/PII review, deduplication, decontamination, quality labels, compute budget, training plan and evaluation benchmark exist.
- Separate RAG, embedding generation, fine-tuning and pretraining.
- Exit: reproducible training manifest, held-out evaluation, safety tests, model card and rollback plan. No training is implied by previous phases.

## 11. Priority order and critical path

Critical path:
**Evidence integrity → acquisition security → source policy → connector contract → safe parsing → storage/indexing → retrieval → claim/citation verification → knowledge/memory → creation → agents/UI/operations.**

Parallel work permitted only when dependencies are stable:
- Documentation and test harness can proceed alongside evidence-core work.
- Connector research can proceed alongside acquisition threat modelling.
- UI prototypes can proceed after API contracts are stable, but cannot bypass policy.
- Model/provider abstraction can be designed early, but agent autonomy and training remain gated.

Priority ranking:
- P0: correctness, provenance, SSRF/security, license/policy, data integrity, reproducible tests.
- P1: connector framework, parsing, dataset manifests, search/retrieval, citation verification.
- P2: knowledge graph, memory, learning and creation workflows.
- P3: specialist agents, broad automation, advanced model training and distributed scale.

## 12. Risk register

| Risk | Severity | Mitigation / evidence required |
|---|---|---|
| Arbitrary URL fetch / SSRF | Critical | DNS/IP-aware gateway, redirect checks, adversarial tests |
| Incorrect license inference | Critical | Store provider claim separately from reviewed permission; deny by default |
| Prompt injection through sources | Critical | Data/instruction separation, scoped tools, red-team tests |
| Evidence corruption or lost history | Critical | Immutable versions, transactions, backups, restore tests |
| Unsupported synthesis claims | High | Claim-span citations, entailment evaluation, abstention |
| API policy/rate changes | High | Connector config, docs review, 429/backoff, live smoke checks |
| Parser resource exhaustion | High | Sandboxed parsing, quotas, hostile fixtures |
| Secret/PII leakage | High | Secret management, redaction, data minimization, scanning |
| Unbounded cost/agent loops | High | Budgets, step/time limits, circuit breakers |
| Stale or duplicate knowledge | Medium/High | Source versioning, content hashes, freshness and invalidation |
| Premature distributed complexity | Medium | Measure first; modular monolith and migration path |
| Misleading training claims | High | Explicit operation taxonomy and separate training acceptance gate |

## 13. Current baseline and known gaps

As of this roadmap:
- Present: validated evidence records, SQLite evidence storage/search, acquisition attempt ledger, bounded allow-listed text acquisition, multi-topic coordination, research plans and runner bridge, conservative HTML metadata extraction, Crossref/arXiv/Europe PMC metadata discovery.\n- **Security audit finding / implementation update:** the acquisition transport now has a production-path HTTPS connection that resolves A/AAAA through the configured resolver, rejects the entire answer set if any address is non-global/special-use, connects to the exact validated sockaddr without a second DNS lookup, and preserves TLS hostname verification/SNI. Redirects are not followed. Regression tests cover IPv4/IPv6 special-use addresses, mixed public/private answers, DNS rebinding-shaped responses, and pinned socket/TLS hostname behavior. Latest CI for the transport implementation is still pending; the immediately preceding SQLite hardening CI passed. This is not yet a production security certification: independent adversarial review, live controlled integration tests, egress firewall/network isolation, resolver behavior under operational DNS failures, retry/fallback review, and full end-to-end redirect/policy tests remain Phase 2 exit gates.
- Automated CI: latest verified code commit and run evidence must be read from GitHub Actions; documentation commits may have a separate pending run.
- Not yet established: production-grade DNS/IP-aware SSRF defense, complete terms/license decision workflow, robust PDF/scientific dataset ingestion, source catalogue governance, OpenAlex/PubMed/HEPData/NASA/NIST/Materials Project connectors, lexical/vector retrieval, claim-level synthesis, contradiction evaluation, knowledge graph, memory service, creation workbench, agents, authentication, multi-user isolation, backup/restore and production deployment.
- Live provider health and policy compliance are not proven by mocked unit tests.
- No model training has occurred in this implementation.

## 14. Definition of done

A feature is done only when:
- Requirement and acceptance criteria are stable and traceable.
- Design and threat model are reviewed for relevant risks.
- Implementation has explicit contracts and useful errors.
- Unit, contract, integration, negative, regression and security tests appropriate to risk pass.
- CI is green for the exact commit being reported.
- Docs, examples, migrations and operational notes are updated.
- Limitations and unverified areas are stated.
- No secrets, unauthorized data, hidden test skips or false completion claims remain.

A phase is not a promise that all future phases are finished. The roadmap is complete as a planning artifact; product implementation advances phase by phase with evidence.

## 15. Source policy registry implementation update

A first fail-closed, auditable SQLite source-policy registry is now implemented in src/uri_core/source_policy.py and documented in docs/SOURCE_POLICY_REGISTRY.md.

Implemented behavior:
- Explicit exact-host policies with provider identity, HTTPS terms URL, review time, expiry, reviewer, approved/denied decision, scoped actions (metadata, full_text, dataset), permission basis, attribution obligation, and separately stored provider-reported license claim.
- Exact-host + HTTPS + standard-port evaluation. Missing, denied, future-dated, expired, or action-mismatched policy decisions fail closed.
- Revocation disables the active policy and appends a revocation event; event history is queryable.
- Optional TextSourceFetcher integration checks the selected action before network access. Existing callers remain backward compatible when no registry is injected; production deployment MUST inject the registry and MUST NOT rely on the legacy terms-reviewed-host set alone.
- Regression coverage includes exact-host boundaries, action scope, expiry, denial, revocation, malformed URLs, repeated connection lifecycle, and acquisition-before-network enforcement.

Important limitations / next gates:
- This is not legal advice, an automated license parser, or a proof of rights. Provider license labels remain untrusted claims.
- Registry enforcement is currently opt-in for compatibility. Before production, wire a mandatory registry into every acquisition entry point and remove/disable bypass paths.
- Multi-user identity, signed approvals, dual-control review, policy migration, external audit export, and egress firewall enforcement remain unimplemented.
- CI and live deployment validation must be read for the exact current branch head; no test result is inferred from an earlier commit.

## 16. Security research notes

The SSRF design follows OWASP guidance: exact normalized host allow-listing, validate every A/AAAA answer, reject special-purpose/multicast ranges (including IPv4-mapped IPv6 and NAT64 translation prefixes), connect to the validated sockaddr without a second DNS lookup, preserve original hostname for TLS SNI/certificate checks, refuse redirects, and apply the same policy to retries/fallbacks. Network egress restrictions are a separate defense-in-depth requirement. Resolver timeout/SERVFAIL/NXDOMAIN and NODATA handling must be operationally distinguished; one absent address family is not necessarily an error if the other returns valid addresses. See OWASP SSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html.

OpenAlex is a candidate future connector, not yet implemented. Its current API documentation describes credit-based limits, request-rate limits, a polite pool, and free API-key options; connector design must use runtime rate-limit headers, bounded pagination, a shared per-key budget, and no key rotation to evade limits. See https://help.openalex.org/api/authentication/ and https://github.com/ourresearch/openalex-docs/blob/main/how-to-use-the-api/rate-limits-and-authentication.md.

### Phase 3 connector update — OpenAlex

OpenAlex Works metadata discovery has now been implemented as `OpenAlexProvider` alongside Crossref, arXiv, and Europe PMC. It captures provider identifiers, DOI, authors, publication year, venue, open-access flags, provider license claim, and selected rate-limit headers. Optional credentials use a Bearer header; contact email is supported for polite-pool identification. A coordinated rate-budget scheduler, bounded cursor pagination, 429/Retry-After scheduling, live smoke tests, and production connector health monitoring remain open Phase 3 work. OpenAlex documentation: https://help.openalex.org/api/authentication/.


### PubMed connector implementation update

`PubMedProvider` now exists in `src/uri_core/discovery.py` and is exported from the package. The adapter performs sequential ESearch then ESummary metadata requests, maps PMID/title/authors/journal/date/DOI, includes required `tool` and `email` identifiers, and optionally accepts an API key. It intentionally does not retrieve abstracts/full text or bulk XML. A cross-process shared scheduler, retry/429 coordination, live integration verification, and exact-head CI verification remain Phase 3 exit gates. NCBI usage guidance: https://www.ncbi.nlm.nih.gov/home/about/policies/ and https://www.ncbi.nlm.nih.gov/books/NBK25501/.
