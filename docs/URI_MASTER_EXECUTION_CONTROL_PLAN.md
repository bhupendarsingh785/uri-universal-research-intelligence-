# URI Master Execution & Verification Control Plan

**Document status:** Active execution baseline (planning/control document; not a claim of implementation completion)
**Baseline branch:** `main`
**Baseline merge commit:** `7bfa4429df69edb209aef779fcccfbc2be8586d5`
**Working branch:** `uri/master-execution-control-plan`
**Policy:** Preserve approved requirements; additive and reversible changes by default; no PR merge without explicit user approval.

## 1. Mission and non-negotiable outcome

Build URI as a user-controlled, multi-domain research and engineering platform that can plan research, discover permitted sources, acquire and validate material, preserve provenance, retrieve evidence, verify claims, maintain versioned knowledge, produce learning and creation artifacts, and coordinate bounded specialist agents.

The objective is not to maximize module count or data volume. The objective is a coherent end-to-end system whose capabilities have explicit contracts, safe failure behavior, traceable evidence, tests, operational controls, and documented limitations.

No engineering process can honestly guarantee zero defects. URI will instead require evidence proportional to risk, expose known weaknesses, and block release when required gates fail.

## 2. Baseline verified from GitHub main

Repository: `bhupendarsingh785/uri-universal-research-intelligence-`

Inspected main-branch inventory:
- Python package modules: `acquisition.py`, `discovery.py`, `metadata.py`, `models.py`, `plan_runner.py`, `quality.py`, `rate_limit.py`, `research.py`, `research_plan.py`, `service.py`, `source_policy.py`, `store.py`, and package exports.
- Test files: acquisition, discovery, evidence registry, metadata, plan runner, rate limit, research, research persistence, research plan, source policy, and store hardening.
- Documentation includes master requirements, roadmap, traceability, implemented status, source policy, discovery, plan runner, research plan, multi-topic research and evidence registry.
- The merge commit's GitHub Actions push runs #130 and #131 were completed successfully. Run #131's Python 3.11, 3.12 and 3.13 jobs all reported success.

This is evidence that the current test workflow passed for that merge commit. It is not a full product acceptance test, security certification, live-provider validation, or proof of zero defects.

### Existing capabilities (must be re-audited before relying on them)
- Evidence record model and SQLite evidence registry/search.
- Research attempt persistence and plan-runner bridge.
- Multi-topic bounded fetch coordination.
- Conservative HTML metadata/text extraction.
- HTTPS acquisition with allow-listing and DNS/IP pinning protections described in existing docs.
- SQLite source-policy registry with scoped decisions, expiry/revocation and audit history.
- Metadata discovery adapters for Crossref, arXiv, Europe PMC, OpenAlex and PubMed.
- Shared SQLite provider request-slot scheduler.

### Known limitations to retain visibly
- Source-policy injection and shared limiter injection are backward-compatible optional interfaces; production wiring must prove there is no bypass path.
- Shared slot pacing is not a complete Retry-After/429/retry/budget/circuit-breaker system.
- Pagination, live provider contract validation and source-specific connector coverage remain incomplete.
- HTML extraction is not safe scientific document ingestion. PDF/XML/CSV/TSV/JSON/ZIP and domain-specific data parsers are not a complete ingestion system.
- No hybrid lexical/vector retrieval, claim-level evidence synthesis, contradiction engine, knowledge graph, persistent memory service, learning/creation workbench, specialist agent runtime, user-facing application, production deployment or model training is claimed complete.
- Current package is an early Python core; multi-user, operational and production requirements are not satisfied merely by CI passing.

## 3. Product requirements that must never be dropped

Carry forward all requirements in `docs/MASTER_REQUIREMENTS.md` and the roadmap, including the confirmed REQ-RESEARCH-CREATE-001..008:
1. Beginner-friendly and expert-level research workflows.
2. Multi-domain, multi-topic, multi-source research with bounded concurrency.
3. Evidence synthesis with citations, provenance, contradictions and uncertainty.
4. Learning paths, glossaries, concept maps, notes and reusable knowledge.
5. Creation of inspectable/editable/testable software, tools, DSLs, experiments, designs and learning artifacts.
6. Complete specifications, implementation, error handling, tests and reproducible verification for executable outputs.
7. User control, source rights, privacy, security, budgets and approval gates.
8. Extensible connectors and model providers with explicit contracts.

Also preserve:
- Data acquisition is not model training.
- Metadata, abstract, full text, structured dataset, failed, blocked, partial and quarantined states remain distinct.
- Provider-reported license labels, open-access flags and public availability are not legal permission.
- Data-volume aspirations are not achieved metrics or permission to bypass terms.
- Do not import ASTRA/Toonistaan-only constraints into URI unless explicitly approved.
- No tests removed, skipped, weakened or made non-blocking to force green CI.
- No automatic merge, release, deployment, destructive action or externally visible action without the required approval.

## 4. System architecture — stable dependency order

The system must maintain these trust boundaries:

User/API and identity
→ task orchestrator and versioned research plan
→ source discovery
→ source catalogue and policy decision
→ policy-enforced acquisition gateway
→ isolated parsers and quarantine
→ evidence registry and immutable provenance
→ object storage plus relational metadata
→ lexical/vector/structured indexes
→ hybrid retrieval and reranking
→ atomic claim extraction and citation linking
→ verification, contradiction and uncertainty
→ versioned knowledge graph and memory
→ learning/creation workbench
→ restricted sandbox and artifact validation
→ permissioned specialist agents and user-facing product.

Cross-cutting controls:
- Authentication, authorization, consent, tenant isolation and approval policy.
- Secret management and redacted logs.
- Request/byte/storage/token/compute budgets.
- Audit trail, task checkpoints, cancellation and idempotency.
- Dependency and supply-chain review.
- Metrics, tracing, backup, restore, retention and deletion propagation.
- Evaluation datasets and release gates.

Agents must never bypass policy, access raw secrets, promote retrieved text to trusted instructions, or authorize their own privilege expansion.

## 5. Execution stages and exit gates

### Stage 0 — Repository, requirements and architecture baseline
**Work:** Inventory every source file, public API, test, dependency, workflow, requirement ID, document and current branch status. Reconcile stale/contradictory docs. Create requirement-to-design-to-code-to-test-to-CI traceability and a risk register. Confirm migration and compatibility contracts.
**Exit gate:** Every known requirement has an owner/status/dependency/acceptance test; all existing modules are classified as implemented-unverified, verified, incomplete, blocked or not implemented; no contradictory completion claims remain.

### Stage 1 — Evidence core and durable data integrity
**Work:** Validate field types and immutable metadata; content hashes; source identifiers and version relationships; append-only evidence versions; idempotency; transaction/concurrency behavior; schema migrations; backup/restore; retention/deletion; data corruption handling.
**Exit gate:** Round-trip, duplicate, concurrent writer, process restart, migration, corruption, backup restore, deletion and provenance tests pass. Raw and derived objects remain distinguishable.

### Stage 2 — Acquisition security gateway
**Work:** Make source policy mandatory in production composition; remove bypass paths; centralize all outbound HTTP; host/action allow-lists; DNS A/AAAA validation and IP pinning; redirects revalidated or refused; response/header/body/time limits; content sniffing; TLS; per-provider and per-host pacing; egress restrictions; safe logging.
**Exit gate:** All acquisition entry points are policy-gated. Adversarial SSRF, DNS rebinding, URL parser disagreement, redirect, IPv4/IPv6, timeout, oversized response and policy-denial tests pass. Deployment egress controls are demonstrated separately.

### Stage 3 — Connector framework and provider governance
**Work:** Shared adapter contract for search, fetch, pagination, auth, rate policy, Retry-After, retries, errors, caching, freshness, provider health, schema versions, contact identity and usage budgets. Retain existing adapters and add source-specific connectors only after current official documentation and terms review.
**Exit gate:** Every connector passes reusable contract tests, pagination and failure tests, and a controlled live smoke test. Live tests are scheduled/rate-limited and do not download full text by default.

### Stage 4 — Secure ingestion and dataset integrity
**Work:** Separate parsers for HTML, PDF, XML, JSON, CSV, TSV, ZIP and scientific formats. Verify content signatures rather than trusting file extensions/Content-Type. Enforce size, entry count, nesting, decompression ratio, path traversal, symlink and time/memory limits. Disable XML external entities/DTDs. Quarantine malformed or unsafe inputs. Hash raw and normalized objects. Maintain dataset manifests, versions, per-file rights, checksums, partial download state and lineage.
**Exit gate:** Representative valid, malformed, hostile, oversized, truncated and archive-bomb fixtures pass in constrained parser workers. No parser executes embedded code. Resource limits and quarantine are verified.

### Stage 5 — Storage, indexing and hybrid retrieval
**Work:** Keep relational provenance as source of truth; object storage for permitted content; lexical index; vector index with embedding model/version metadata; structured indexes; filters and access-control enforcement; hybrid fusion; reranking; cache invalidation; index rebuild/version migration.
**Exit gate:** Benchmark exact identifiers, rare terminology, multilingual queries, long documents, metadata filters, ACL isolation, stale versions and index rebuild. Report recall/precision/latency and failure cases.

### Stage 6 — Evidence reasoning and claim verification
**Work:** Decompose questions; extract atomic claims; link sentence/claim to exact evidence spans; check entailment, contradiction, independence, date relevance, source quality and missing evidence. Distinguish sourced fact, calculation, inference, hypothesis and recommendation. Calibrate abstention; do not turn model confidence into truth.
**Exit gate:** Curated benchmark measures citation precision/coverage, claim support, contradiction recall, freshness, source diversity and abstention. Unsupported claims are surfaced rather than hidden.

### Stage 7 — Knowledge graph and persistent memory
**Work:** Entity resolution; typed relationships; evidence provenance on each edge; versioned facts and decisions; user/session/tenant isolation; correction, supersession, expiry, export and deletion; memory poisoning controls; retrieval permissions.
**Exit gate:** Replay, conflict, correction, stale fact, poisoned input, cross-user isolation, deletion propagation and backup restore tests pass.

### Stage 8 — Learning and creation workbench
**Work:** Convert verified research into learning plans, glossary, concept map, structured notes and editable artifacts. Build at least one complete creation path (e.g. DSL/tool builder) with grammar, parser/validator, examples, diagnostics, tests, reproducible builds and artifact provenance.
**Exit gate:** A user can go from research goal to cited learning artifact and a working, editable, validated creation artifact. Negative examples and reproducibility tests pass.

### Stage 9 — Permissioned agents and orchestration
**Work:** Task state machine; specialist agents with narrow contracts; scoped tools; explicit external policy enforcement; checkpoints; bounded steps/time/tokens/cost/retries; cancellation/resume; audit; approval gates; prompt-injection and memory-poisoning defenses; independent validation before actions.
**Exit gate:** Adversarial tool misuse, privilege escalation, prompt injection, memory poisoning, exfiltration, runaway loops, cascading failure, cancellation and restart recovery tests pass. High-impact actions require external authorization.

### Stage 10 — Product interface, identity and operations
**Work:** API/UI; authentication; roles; tenant isolation; user workspace; source approval; task/evidence/artifact review; export; accessible status; telemetry; alerts; secret management; SBOM/dependency scanning; backup/restore drills; incident runbooks; deployment and rollback.
**Exit gate:** Clean deployment and rollback; permission tests; tenant-isolation tests; backup restore; operational alert drills; security review; user journey E2E pass.

### Stage 11 — Optional model learning/training program
**Work:** Keep retrieval, embedding generation, fine-tuning and pretraining distinct. Verify dataset rights, consent/PII, provenance, deduplication, contamination, quality labels, data splits, compute budget, reproducible environment, safety evaluation and model card.
**Exit gate:** Reproducible training manifest, held-out evaluation, leakage/contamination review, safety tests, model card, rollback and human review. No training claim before a real training run and evaluation artifact exist.

### Stage 12 — Full-system release verification
**Work:** Clean install, migration, full E2E research journey, source review, ingestion, retrieval, claim verification, memory, creation, agent approval, export, failure recovery, security, performance, privacy, backup/restore and docs.
**Exit gate:** All P0/P1 requirements are verified or explicitly blocked with accepted risk; exact release commit CI is green; live integration evidence and test artifacts are attached; known limitations and operating instructions are published. No unresolved critical/high security issue may be silently waived.

## 6. Research and design rules before implementation

For each stage, produce a mini research dossier before code:
1. Primary official specifications and current provider docs.
2. Relevant security standards and threat model.
3. Existing code and dependency audit.
4. Architecture alternatives and reason for chosen design.
5. Data contracts, state transitions and failure semantics.
6. Acceptance criteria and test matrix.
7. Migration/compatibility plan.
8. Operational controls, metrics and rollback.
9. Risks, unknowns and externally blocked validation.
10. Implementation checklist and exit gate.

Research must be current when provider policy, API behavior, security advisories or versions can change. Prefer primary sources and standards. Record access date and version. Do not turn a search result into a legal or scientific conclusion without verification.

## 7. Security and AI risk controls

Use continuous risk management aligned to NIST AI RMF functions: Govern, Map, Measure, Manage. Treat it as a lifecycle framework, not a one-time checklist.

Threat scenarios include:
- SSRF, DNS rebinding, parser disagreement, redirects and internal network access.
- Malicious PDF/XML/ZIP, decompression bombs, parser exploits and resource exhaustion.
- Prompt injection in web pages, papers, datasets, tool output and code.
- Memory poisoning, cross-user leakage, credential exfiltration and privilege escalation.
- Unbounded agent loops, cost exhaustion, unsafe code execution and supply-chain compromise.
- License/terms violations and accidental training on unauthorized data.

Controls:
- Least privilege and deny-by-default policy.
- Data/instruction separation; untrusted content never becomes authority.
- Parser isolation and resource quotas.
- External policy checks independent of model decisions.
- Human approval for destructive, financial, administrative or externally visible actions.
- Structured audit events with secret/PII redaction.
- Repeatable adversarial testing after material prompt/model/tool/memory/retrieval changes.

## 8. Quality, testing and evidence policy

Each feature receives appropriate:
- Unit and property/boundary tests.
- Contract tests for providers and storage adapters.
- Integration tests for DB, object store, policy and indexing.
- End-to-end tests for user-visible journeys.
- Security/adversarial tests.
- Resilience tests for timeouts, 429/5xx, retries, partial reads/writes, restart and cancellation.
- Performance tests for throughput, latency, memory and storage.
- Evaluation benchmarks for research quality and model behavior.

For every defect record:
- Reproduction and expected/actual behavior.
- Root cause and affected module/version.
- Fix commit.
- Regression test.
- Retest result and CI run.

Never hide skipped tests. Report test counts, skipped/xfail reasons, environment, commit SHA and workflow run. A green test suite is evidence, not proof of defect-free software.

## 9. Requirement and work-item tracking contract

Every requirement/work item must have:
- Stable ID and original user wording/reference.
- Priority (P0–P3), risk, owner and dependency.
- Design and research references.
- Implementation paths and public contracts.
- Positive, negative, boundary and failure tests.
- Status: Not started / In progress / Implemented / Verified / Blocked / Released.
- Exact commit and CI evidence.
- Residual risks and operational limitations.

A requirement is not Verified merely because a module exists. A phase cannot be closed by documentation alone.

## 10. Priority backlog after baseline

P0:
1. Finish Stage 0 inventory and reconcile status documents.
2. Audit evidence store/model and add integrity/migration/backup tests.
3. Prove mandatory policy and limiter wiring at composition boundary.
4. Centralize outbound network and close bypasses.
5. Resolve rate limiter config consistency and add shared cooldown/429/retry semantics with bounded policy.
6. Create hostile-file/parser threat model before accepting binary content.

P1:
7. Connector contract, pagination, live smoke test framework.
8. Dataset manifests and secure ingestion.
9. Hybrid search and retrieval evaluation.
10. Claim/evidence model and verification benchmark.

P2:
11. Knowledge graph and versioned memory.
12. Learning/creation vertical slice.
13. Agent orchestrator and restricted tools.

P3:
14. User interface, multi-user operations and deployment hardening.
15. Optional model training after rights and evaluation gates.

Do not begin downstream work if its upstream security/data contract is unstable.

## 11. Research references consulted for this plan

- OWASP SSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
  - Exact host allow-listing, validate all DNS answers, connect to the validated address while preserving TLS hostname verification, and apply controls to retries/fallbacks.
- OWASP File Upload Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
  - Validate file type rather than trusting headers/extensions; enforce size/access/storage controls; account for XML/ZIP bombs and parser risks; defense in depth.
- OWASP AI Agent Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
  - Least privilege, untrusted input boundaries, memory isolation/integrity, approval for high-impact actions, bounded chains/costs and adversarial testing.
- NIST AI RMF 1.0: https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-ai-rmf-10
  - Govern, Map, Measure and Manage as continuous lifecycle risk functions.
- NIST AI RMF Core: https://airc.nist.gov/airmf-resources/airmf/5-sec-core/
- Microsoft RAG evaluation guidance: https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-llm-evaluation-phase
  - Groundedness/faithfulness and completeness should be evaluated, with workload-specific target ranges rather than a single universal score.
- TREC 2025 RAG track paper: https://trec.nist.gov/pubs/trec34/papers/cfdalab.rag.pdf
  - Example research direction: lexical + neural retrieval, reranking, query decomposition, sentence-level attribution and coverage/support metrics. This is a research reference, not an automatic URI design mandate.
- Reproducibility guidance: https://portal.mlcloud.uni-tuebingen.de/user-guide/research_data_management/reproducibility/
  - Record dataset/software versions, parameters, seeds, preprocessing and lineage; checksums verify integrity but do not replace provenance.

All source-specific provider quotas, licenses, API semantics and versions must be checked against their current official primary documentation at implementation time.

## 12. Stage 0 — preliminary code-review findings (not yet confirmed defects)

The following are concrete review leads observed during an initial source read. They are intentionally classified as **audit findings to validate**, not automatically declared bugs. Each must receive a reproduction/test or a documented design decision before implementation.

1. **Shallow immutability of evidence metadata:** `EvidenceRecord` is a frozen dataclass, but its `metadata` field is a mutable dictionary and nested values can remain mutable. Decide on defensive deep-copy/freeze semantics and test mutation before/after persistence.
2. **Structured data representation gap:** `EvidenceStatus.STRUCTURED_DATA` exists, but `EvidenceRecord` only permits non-empty `content` for `FULL_TEXT`. Define structured-data manifests/object references and schema/version fields instead of overloading text content.
3. **URL-only evidence uniqueness:** SQLite uniqueness is based on normalized URL. This prevents overwrite but does not model changed versions at the same URL, DOI/PMID equivalence, mirrors, content hashes or source revisions. Design identity vs version vs content-hash semantics before changing the schema.
4. **Clock injection and reproducibility:** Research persistence timestamps are generated inside the service. Assess injectable clocks and deterministic task/run identifiers for reproducible tests and replay.
5. **Failure observability contract:** The multi-topic runner converts exceptions into generic network-error outcomes. Verify that the promised protected operational logs actually exist and are correlated; otherwise add a safe structured event sink and avoid claiming logs that are not emitted.
6. **Discovery network boundary:** Discovery adapters issue outbound HTTP requests directly through their provider openers and only optionally use the shared rate limiter. Discovery is not the same action as full-text acquisition, but it still needs a centralized, constrained egress/timeout/redirect/response policy and explicit provider policy classification.
7. **Shared limiter configuration consistency:** The scheduler shares request slots but does not persist/compare the configured interval across workers. Workers pointed at one DB with different intervals could silently apply inconsistent pacing. Add a configuration fingerprint/consistency check or a single authoritative provider policy store.
8. **Retry and cooldown gap:** The scheduler reserves proactive slots but does not coordinate Retry-After/429 cooldown, bounded retry budgets, jitter, circuit breaking or provider credit budgets. Add explicit finite state and tests; never retry policy denials or permanent errors.
9. **Source discovery error visibility:** Provider failures are isolated, but verify whether enough safe structured context is preserved for diagnosis without logging secrets or raw response bodies.
10. **Parser resource boundaries:** The HTML parser has no standalone input-size/CPU budget in its interface. Before accepting PDF/XML/ZIP or other untrusted formats, define isolated worker limits, decompression caps, quarantine and cancellation.
11. **Source policy and audit durability:** Review event history has append-only triggers, while current-state rows are mutable by design. Test crash/recovery consistency between current state and event history, concurrent reviews/revocations, database tampering assumptions and restore behavior.
12. **Schema migration lifecycle:** Inspect all current tables and initialization paths for versioned migrations, upgrade/downgrade policy, transaction safety and old-database fixtures. Do not treat CREATE TABLE IF NOT EXISTS as a complete migration system.
13. **Documentation drift:** The README and status/traceability documents have historically contained older connector and CI descriptions. Reconcile every statement with exact main-branch files and Actions runs; preserve old defect history without presenting stale status as current.
14. **Provider adapter contract gaps:** Verify pagination, maximum response size, malformed payload behavior, date parsing, retry headers, auth redaction, provider identity and live schema drift consistently across all five adapters.

No code fix is authorized by this list alone until each lead is reproduced or confirmed against contracts. The first implementation work should prioritize confirmed P0 correctness/security/data-integrity findings.

## 13. Immediate execution checklist

- [ ] Stage 0: enumerate all repository files and public interfaces, including hidden workflow/config files.
- [ ] Stage 0: reconcile README, master requirements, traceability, status and roadmap against actual main.
- [ ] Stage 0: build a complete requirement-to-code-to-test-to-CI matrix.
- [ ] Stage 0: inventory dependencies, license notices, security advisories and secret-scanning status.
- [ ] Stage 0: create risk register and prioritized defects with severity and evidence.
- [ ] Stage 0: publish a reviewable baseline PR; do not merge automatically.
- [ ] Stage 1: begin only after Stage 0 findings and contracts are recorded.

**Current execution state:** Stage 0 research/control plan documented. Full repository file-by-file code audit and complete requirement mapping are still pending. No claim is made that Stage 0 is complete.


### 12.1. Stage 0 — confirmed repository and documentation audit update (2026-12-20)

This update records additional checks against the current `main` branch and the exact PR #4 head. It does not close Stage 0.

**Repository inventory confirmed from GitHub directory listings**
- 13 package files under `src/uri_core/` (12 implementation modules plus `__init__.py`).
- 11 test modules under `tests/`.
- One workflow, `.github/workflows/ci.yml`.
- 10 documentation files under `docs/`.
- `pyproject.toml` declares Python `>=3.11`, no runtime dependencies, and pytest as the only development dependency.

**CI evidence update**
- PR #4 exact head: `be468d703a10124f6bbfcd7a65d54f4606108b0b`.
- GitHub Actions workflow run #138 (run ID `50592489649`), event `pull_request`, completed with conclusion `success`.
- This is exact-head CI evidence for the current documentation/control-plan branch. It is not a security scan, live provider test, or product acceptance test.
- The PR remains open and draft. No merge was performed.

**Confirmed documentation consistency issues**
1. `docs/SCHOLARLY_SOURCE_DISCOVERY.md` contains literal escaped newline text (`\\n`) between provider bullets instead of actual Markdown line breaks. This is a documentation rendering defect; it does not by itself demonstrate a runtime defect.
2. The same discovery document says “Current providers” are three adapters, then lists five. The opening count is stale and must be corrected.
3. `docs/REQUIREMENT_TRACEABILITY.md` contains multiple historical “CI pending” labels alongside later successful run references. Historical defect/retest records must remain, but current capability status needs an explicit latest-evidence column or update so readers do not mistake stale pending labels for current state.
4. `README.md` currently lists Crossref, arXiv, Europe PMC, OpenAlex and PubMed in the current implementation paragraph; the scholarly discovery doc's “three” count is inconsistent with that list.
5. The traceability table records source-policy enforcement as optional for backward compatibility and says production wiring must be mandatory. This is a known release blocker, not a completed production control.

**Confirmed architecture/control observations from source and docs**
- `TextSourceFetcher` checks the registry only when a `source_policy_registry` instance is supplied; `None` preserves a legacy path. The code and docs both acknowledge this. Production composition has not yet been located/verified because there is not yet an application composition root in the inspected inventory.
- `discovery.py` uses provider-specific `urllib` openers and does not share the constrained, DNS-pinned acquisition transport. Provider endpoints are fixed in adapter code, but default urllib redirect handling and the absence of one common outbound policy boundary require explicit security review. Do not conflate scholarly metadata discovery with full-text acquisition permission.
- `pyproject.toml` has no runtime dependency declarations and the only workflow runs pytest on Python 3.11–3.13. No separate lint, type-check, dependency audit, secret scan, SBOM, security test, coverage threshold, or integration/live-provider workflow is configured in the inspected workflow inventory. This is an observed CI coverage gap, not evidence that vulnerabilities exist.
- The evidence-store identity/versioning, mutable nested metadata, structured-data payload representation, injected clock, schema migrations, and provider scheduler configuration/retry gaps remain audit leads from §12; they have not yet been fully reproduced or closed.

**Stage 0 work still required**
- Read and map every implementation module and every test module, not only the initial subset.
- Extract every stable requirement ID and acceptance criterion from the master requirements and architecture roadmap into a requirement-to-code-to-test-to-CI matrix.
- Inspect all schema creation and transaction paths; design and test a migration lifecycle before schema changes.
- Review all outbound HTTP paths, including redirect handling, timeout/response limits, DNS/egress behavior, and secret redaction.
- Inspect all tests for actual assertions and negative-path coverage; do not infer coverage from filenames.
- Review package metadata, license notices, dependency provenance, workflow permissions/actions pinning, branch protection and available security controls.
- Reconcile documentation without deleting historical defect records.
- Publish the Stage 0 audit matrix and risk register before starting broad code changes.

**Classification:** confirmed documentation defects and control/coverage gaps are recorded above. Other §12 items remain unconfirmed audit leads. Stage 0 remains **In progress**.


## Additive workstream — Language & Technology Creation Workbench

The user-confirmed creation requirement is expanded in `docs/URI_LANGUAGE_AND_TECHNOLOGY_CREATION_WORKBENCH.md` and `docs/MASTER_REQUIREMENTS.md` §3.2 (REQ-LANG-001..014). This is a target specification, not implementation evidence.

Dependency order:
1. Finish Stage 0 traceability and core security/data contracts.
2. Establish artifact workspace, provenance, approval, sandbox and reproducible-build contracts.
3. Implement the minimum original DSL vertical slice (spec → lexer/parser → AST → semantic validation → interpreter/VM → diagnostics → tests/docs).
4. Add self-adversarial validation (negative/boundary/property/fuzz/differential/regression), defect quarantine and repair evidence.
5. Add LLVM/MLIR/WebAssembly/native backends only when workload research justifies them; measure build complexity, portability, licensing and resource cost.
6. Expand into general-purpose and domain-specific languages only after the first vertical slice passes all gates.

Exit gate: no language is called complete without an executable implementation, explicit semantics, negative and regression coverage, sandbox verification, reproducible build/run instructions, release level, and exact CI evidence. Never let an agent weaken tests or mutate protected branches without approval.
