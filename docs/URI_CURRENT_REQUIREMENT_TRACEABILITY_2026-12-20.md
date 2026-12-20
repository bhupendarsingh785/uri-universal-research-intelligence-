# URI Current Requirement Traceability — 2026-12-20

**Repository:** `bhupendarsingh785/uri-universal-research-intelligence-`  
**Branch:** `uri/head-agent-orchestration-v1`  
**Code verification baseline:** `1e62a5401b6400228fc9ac2a5cd16dbcefa625d9`  
**Exact-head CI:** [50609297090](https://github.com/bhupendarsingh785/uri-universal-research-intelligence-/actions/runs/50609297090) — passed all jobs, including full-history secret scan, Python 3.11/3.12/3.13, Python 3.12 dependency audit/Bandit, and PostgreSQL 16 integration.  
**Latest documentation-only audit commit at time of writing:** `2207c8504c119d3f1ebe58ed6a0635f1e51be6e0`; its own CI run must be checked separately.

This matrix supersedes the older first-slice traceability table. It is conservative: group status remains **In progress** until every acceptance criterion for that requirement is met. "Implemented" means a code path exists; "Verified" means the listed automated checks passed at the cited code baseline; neither means production release.

## 1. Research, learning and creation

| Requirement | Current implementation | Tests/evidence | Status and remaining gap |
|---|---|---|---|
| REQ-RESEARCH-CREATE-001 — friendly research experience | Research plan contracts, multi-topic runner, Head Agent planning/delegation; no finished user-facing application | `research_plan.py`, `research.py`, `agents.py`; `test_research_plan.py`, `test_research.py`, `test_agents.py` | **In progress.** CLI/API/UI, beginner-to-advanced guided experience and export workflow remain. |
| REQ-RESEARCH-CREATE-002 — multi-domain research | Five scholarly metadata discovery providers, policy-aware discovery gateway, bounded scientific ingestion and multi-topic execution | `discovery.py`, `discovery_gateway.py`, `research_runtime.py`, `scientific_ingest.py`; discovery/runtime/ingestion tests | **In progress.** Broad connector catalogue (including user-requested HEPData/CERN/NIST/NASA/Materials Project), full-text/PDF/dataset download, resumable large transfers, pagination and live provider validation remain. |
| REQ-RESEARCH-CREATE-003 — evidence synthesis | Evidence registry, immutable versions, citation spans, synthesis and contradiction records, semantic triage | `store.py`, `synthesis.py`, `semantic_verifier.py`; evidence/synthesis/semantic tests | **In progress.** Publisher identity/source independence, calibrated uncertainty and independent human scientific review are not automated. |
| REQ-RESEARCH-CREATE-004 — learning and knowledge building | Research/evidence and persistent agent memory primitives | `agent_store.py`, `agents.py`, `synthesis.py`; agent-store and synthesis tests | **In progress.** Structured learning paths, glossary/concept maps, learner progress and reusable knowledge collections are not a complete product slice. |
| REQ-RESEARCH-CREATE-005 — creation tools | Declarative Research Plan DSL v0.1 and language/technology creation workbench specification | `language_dsl.py`, `docs/URI_LANGUAGE_AND_TECHNOLOGY_CREATION_WORKBENCH.md`; `test_language_dsl.py` | **In progress.** General software/tool/experiment/design creation workbench and artifact editing/export are not implemented end-to-end. |
| REQ-RESEARCH-CREATE-006 — end-to-end creation verification | DSL lexer/parser/diagnostics and validated plan execution bridge; sandbox and repair primitives | `language_dsl.py`, `plan_runner.py`, `sandbox.py`, `repair.py`; language/sandbox/repair tests | **In progress.** No full compiler/backend/runtime or end-to-end new-language release; fuzz/property/differential testing and reproducible artifacts remain. |
| REQ-RESEARCH-CREATE-007 — user control and safety | Source-policy registry, tool allowlists, action classes, approval gates, sandbox and safe task replay restrictions | `source_policy.py`, `agent_tools.py`, `sandbox.py`, `worker_queue.py`; policy/tool/sandbox/worker tests | **In progress.** Mandatory production wiring, user-facing source/memory controls, identity/tenant access and network egress enforcement remain. |
| REQ-RESEARCH-CREATE-008 — extensibility | Provider-neutral model router, discovery adapters, agent factory and typed extension seams | `model_router.py`, `discovery.py`, `agent_creator.py`; router/discovery/agent tests | **In progress.** A connector or provider is supported only after its own live contract, rights, data-class and quality acceptance; arbitrary universal support is not claimed. |

**Overall acceptance:** REQ-RESEARCH-CREATE-001..008 remains **In progress** because the eight acceptance criteria in `MASTER_REQUIREMENTS.md` are not all met by one complete user-facing vertical slice.

## 2. Memory, agents and system stewardship

| Requirement | Current implementation | Tests/evidence | Status and remaining gap |
|---|---|---|---|
| Persistent knowledge/memory continuity | SQLite agent registry, scoped/versioned memory, provenance/trust/expiry and audit events; durable task context | `agent_store.py`, `agents.py`; `test_agent_store.py`, `test_agent_store.py` and task resume tests | **In progress.** Full project knowledge graph, cross-system retrieval, encryption/retention/export/deletion UX, backup operations and multi-tenant isolation remain. |
| REQ-HEAD-001 — chief orchestration | HeadAgent planning, delegation, DAG scheduling, verification and run reporting | `agents.py`, `head_runtime.py`, `parallel.py`; agent/head/parallel tests | **Implemented; overall requirement In progress.** LLM-backed planner quality, full application control plane and production operations remain. |
| REQ-HEAD-002 — open-ended agent creation | Specialist contracts support extensible capability strings; trusted executor binding remains application-controlled | `agent_creator.py`, `agents.py`; creator/agent tests | **Implemented with boundary.** Arbitrary model output cannot create executable tools/handlers. |
| REQ-HEAD-003 — agent lifecycle/registry | Stable agent records, definitions, state/counters, task history and audit events | `agent_store.py`; agent-store tests | **In progress.** Full version/retirement/rollback and production registry service remain. |
| REQ-HEAD-004 — system stewardship | Health probes and maintenance planning hooks | `health.py`, `system_runtime.py`; health tests | **In progress.** No always-on production monitor, alert routing or scheduled remediation service. |
| REQ-HEAD-005 — verified self-improvement | Approval-gated checkpoint, digest-pinned sandbox, promotion and rollback contracts | `repair.py`, `sandbox.py`; repair/sandbox tests | **In progress.** Candidate generation/evaluation loop and real target rollback remain; promotion requires explicit approval. |
| REQ-HEAD-006 — memory/continuity | Durable SQLite memory/task/audit records | `agent_store.py`; store/task tests | **In progress.** Backup/restore, cross-host persistence, retention/deletion and retrieval quality need deployment acceptance. |
| REQ-HEAD-007 — provider independence | Provider-neutral router with OpenAI and Gemini adapters | `model_router.py`, `openai_adapter.py`, `gemini_adapter.py`; adapter/router tests | **Implemented; production acceptance pending.** Live credentials, quota, latency and privacy reviews not run. |
| REQ-HEAD-008 — measurable intelligence | Automated regression suite and bounded task outcomes | CI run above; agent/task tests | **In progress.** Versioned planning/evidence/tool benchmark, baseline metrics, cost/latency dashboards and regression evaluation are not complete. |
| REQ-HEAD-009/010 — user authority and honest autonomy | Approval gates, unsafe action quarantine, documented non-autonomy boundaries | `agent_tools.py`, `repair.py`, `acceptance.py`; tool/repair/acceptance tests | **In progress.** Production identity, approval UI and deployment authorization remain. |
| REQ-HEAD-011/012 — scoped tools and delegated authority | Exact-name tool registry, per-agent allowlists, validators and action-class policy | `agent_tools.py`, `agents.py`; tool/agent tests | **In progress.** Short-lived task-scoped credentials and end-to-end privilege attenuation at real integrations remain. |

## 3. Capability breadth and evidence quality

| Requirement | Current implementation | Tests/evidence | Status and remaining gap |
|---|---|---|---|
| REQ-CAPABILITY-001..005 | No closed research-domain list; source and action restrictions are applied at concrete network/tool/side-effect boundaries | `source_policy.py`, `agent_tools.py`, `sandbox.py`, `repair.py` | **In progress.** Full user-facing safe alternatives and broad creation workflows remain. |
| REQ-EVIDENCE-001 — immutable revisions | Versioned evidence snapshots/fingerprints and append-only verification history | `store.py`, `models.py`; evidence/store hardening tests | **Implemented; further production validation pending.** |
| REQ-EVIDENCE-002 — claim-level citations | Exact evidence-version references and quote spans | `synthesis.py`, `semantic_verifier.py`; synthesis/semantic tests | **Implemented; synthesis acceptance remains in progress.** |
| REQ-EVIDENCE-003 — verification traceability | Verifier status/rationale/history; AI verdicts stay NEEDS_REVIEW | `semantic_verifier.py`, `synthesis.py`; semantic tests | **In progress.** Independent reviewer workflow and full contradiction resolution gates remain. |
| REQ-EVIDENCE-004 — claim classes | Synthesis distinguishes evidence-backed statements and model-generated assessment | `synthesis.py`; synthesis tests | **In progress.** Consistent typed claim classes across all user-facing outputs need broader E2E tests. |
| REQ-EVIDENCE-005 — no truth-by-label | Semantic verifier cannot auto-certify scientific truth; source-host diversity is not represented as publisher independence | `semantic_verifier.py`; semantic tests and policy docs | **Implemented policy; scientific review remains human/independent.** |

## 4. Durable tasks, workers and DAG recovery

| Requirement | Current implementation | Tests/evidence | Status and remaining gap |
|---|---|---|---|
| REQ-TASK-001..009 | Durable task ledger, CAS transitions, idempotency, interrupted recovery, safe explicit resume, cancellation, context restore and HeadAgent integration | `agent_store.py`, `agents.py`; `test_task_run_store.py`, `test_head_agent_durable_tasks.py`, `test_head_agent_resume.py` | **Verified in automated CI.** Operational backup/restore and production task-volume testing remain. |
| REQ-WORKER-001..002 | Atomic claims, leases, owner identity and heartbeats in SQLite/PostgreSQL backends | `worker_queue.py`, `postgres_queue.py`; worker tests | **Verified in automated CI.** Target-environment lease tuning and high-contention testing remain. |
| REQ-WORKER-003 — fencing | Monotonic fencing tokens reject stale queue mutations | worker queue implementations/tests | **Partially verified.** Every downstream external side-effect sink must independently enforce idempotency/fencing; this is not integrated end-to-end. |
| REQ-WORKER-004..007 | Safe READ/RESEARCH lease recovery, transient-only bounded retries, DAG-aware dispatch, persistent worker lifecycle | SQLite/PostgreSQL worker queue tests | **Verified in automated CI.** Network partition, graceful host termination and operational drills remain. |
| REQ-WORKER-008 / REQ-DIST-001..006 | PostgreSQL multi-host backend using transactions and `FOR UPDATE SKIP LOCKED`, leases, fencing, DAG reconciliation and real PostgreSQL 16 CI integration | `postgres_queue.py`; `test_postgres_worker_queue.py`; dedicated CI service | **Verified in disposable CI PostgreSQL.** Managed HA, TLS, pooler, failover, partition and production load remain. |
| REQ-DAG-RECOVERY-001..005 | Durable run summaries, run-scoped recovery, dependency release/blocking, unsafe quarantine and event records | `run_status.py`, `postgres_queue.py`; run-status/PostgreSQL tests | **Verified in automated CI.** Production disaster-recovery drills remain. |

## 5. Model routing and semantic verification

| Requirement | Current implementation | Tests/evidence | Status and remaining gap |
|---|---|---|---|
| REQ-MODEL-001..005 | Provider-neutral interface, explicit capability/data-class route policy, transient-only fallback, circuit breaker and environment-injected credentials | `model_router.py`, `openai_adapter.py`, `gemini_adapter.py`; model tests | **Verified with mocked provider contracts.** Live provider and privacy acceptance pending. |
| REQ-MODEL-006 | ProductionAcceptance requires configured live model probes | `acceptance.py`; `test_acceptance.py` | **Blocked pending operator credentials, budget and data-class approval.** |
| REQ-SEMANTIC-001 | Exact immutable evidence versions and quote spans | `semantic_verifier.py`; semantic tests | **Implemented and unit-tested.** |
| REQ-SEMANTIC-002 | Host diversity signal is recorded separately from true source independence | `semantic_verifier.py`; semantic tests | **In progress.** Publisher ownership, funding and research-group independence evidence remains. |
| REQ-SEMANTIC-003..005 | Bounded verdicts, citation-ID constraints, NEEDS_REVIEW boundary, contradiction/uncertainty visibility | `semantic_verifier.py`, `synthesis.py`; semantic/synthesis tests | **Implemented and unit-tested.** Human adjudication and scientific validation remain. |

## 6. Repair, sandbox and production acceptance

| Requirement | Current implementation | Tests/evidence | Status and remaining gap |
|---|---|---|---|
| REQ-REPAIR-001 | Checkpoint and SHA-256 manifest | `repair.py`; repair tests | **Implemented and unit-tested.** |
| REQ-REPAIR-002 | Digest-pinned sandbox contract, resource/path limits, no host fallback | `sandbox.py`, `repair.py`; sandbox/repair tests | **Implemented and unit-tested.** Container-host hardening and escape testing remain. |
| REQ-REPAIR-003..005 | Explicit approval, promotion callback, rollback acknowledgement; no auto-merge/deploy | `repair.py`; repair tests | **Implemented and unit-tested.** Production release authority remains operator-controlled. |
| REQ-REPAIR-006 | ProductionAcceptance preflight requires health, DB, backup/restore, fencing, evidence, live model and sandbox probes | `acceptance.py`; acceptance tests | **Implemented; target acceptance blocked.** No target environment or live credentials configured. |

## 7. Language creation workbench

| Requirement | Current implementation | Tests/evidence | Status and remaining gap |
|---|---|---|---|
| REQ-LANG-001..014 | Research/specification and staged workbench design; Research Plan DSL v0.1 lexer/parser/diagnostics | `language_dsl.py`, `docs/URI_LANGUAGE_AND_TECHNOLOGY_CREATION_WORKBENCH.md`; `test_language_dsl.py` | **In progress.** DSL parser is not a general-purpose language, compiler, VM, backend, package ecosystem or verified language-creation platform. |

## 8. Cross-cutting and production gates

| Area | Current state | Required before release |
|---|---|---|
| Source rights/policy | SourcePolicyRegistry and policy-enforced discovery composition exist | Mandatory production composition, complete source connector policy and network egress enforcement. |
| Security scanning | Ruff, Bandit, pip-audit and full-history Gitleaks are in CI | Secret rotation/remediation if any leak is found; container/image scanning and penetration tests when deployment artifacts exist. |
| GitHub Actions supply chain | Actions pinned to reviewed immutable commit SHAs | Continue reviewing SHA updates and action permissions. |
| Branch governance | Current live repository read found `main` protection disabled and no rulesets | Configure required checks, review, and restricted direct pushes. |
| Observability | Health probes, worker events and provider routing signals exist | OpenTelemetry traces/metrics/logs, SLOs, dashboards, alert routing and incident runbooks. |
| PostgreSQL operations | Disposable PostgreSQL 16 integration in CI | Production TLS, HA, pooling, backups/PITR, restore, failover and RPO/RTO drills. |
| Provider operations | OpenAI/Gemini adapters with mocked tests | Live credentials, budget/quota, latency, privacy/data-residency and fallback contract tests. |
| Artifact supply chain | CI validates source/tests; immutable action pins | Build immutable wheel/container, generate SBOM/provenance and verify artifact digest before promotion. |
| Deployment | No target selected or deployed | Select hosting, stage, production approval, deployment workflow and proven rollback. |
| Open PR governance | PR #9 is draft/open; earlier PRs #1–#8 remain open | Review consolidation audit; do not merge/close automatically. |

## 9. Verification interpretation

At code baseline `1e62a5401b6400228fc9ac2a5cd16dbcefa625d9`, exact-head run `50609297090` passed all jobs. The suite count at the prior implementation baseline was 350 passed per Python version and 9/9 PostgreSQL integration tests; the code was unchanged in the subsequent documentation/CI-only increments through this verification. Full-history Gitleaks passed.

This evidence does not prove zero defects, production reliability, scientific truth, live provider behavior, external sink fencing, production HA, or completed model training. The latest documentation-only commit requires its own exact-head CI before the branch head itself can be called verified.
