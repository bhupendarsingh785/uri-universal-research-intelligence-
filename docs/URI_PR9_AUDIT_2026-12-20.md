> **Historical audit snapshot (2026-12-20):** This audit records an earlier repository/PR state and should not be used as the latest capability or CI inventory. For current exact-head status and requirement mapping, see [URI_CURRENT_VERIFICATION_STATUS_2026-12-20.md](URI_CURRENT_VERIFICATION_STATUS_2026-12-20.md) and [URI_CURRENT_REQUIREMENT_TRACEABILITY_2026-12-20.md](URI_CURRENT_REQUIREMENT_TRACEABILITY_2026-12-20.md). Original findings and history are retained below.

---

# URI PR #9 — Independent Repository Audit (2026-12-20)

**Audited ref:** `uri/head-agent-orchestration-v1`  
**Audited commit before this report:** `8785cd375ef8d5d8647732862de66e8e825ac275`  
**PR:** #9 — open, draft, not merged  
**Audit method:** GitHub PR metadata/diff, complete changed-file list, source/document inspection, exact-head GitHub Actions run and job logs.

## 1. Verified repository and CI state

- PR #9 targets `main` and is still a draft. No merge, deployment, or protected-branch mutation was performed.
- The PR changes 44 files: 27 source/package files and 17 documentation/test files (including 14 test modules; see GitHub changed-file list).
- Exact-head GitHub Actions run `50601970691` completed successfully.
- Python 3.11: 292 collected, 292 passed.
- Python 3.12: 292 collected, 292 passed.
- Python 3.13: 292 collected, 292 passed.
- All three jobs completed their checkout, Python setup, dependency installation, and pytest steps successfully.
- Runner logs also show a Node.js 20 deprecation warning for `actions/checkout@v4` and `actions/setup-python@v5`, and a Node `url.parse()` deprecation warning from the action runtime. These are warnings, not Python test failures.
- This CI workflow runs pytest only. It does not currently establish lint/type-check, dependency vulnerability, secret scanning, SBOM, coverage thresholds, performance, adversarial security, live-provider, deployment, or full end-to-end acceptance.

## 2. Implemented and evidenced in this PR

| Area | Current implementation | Boundary / not implied |
|---|---|---|
| Head Agent | Structured planner, specialist selection/delegation, dependency-aware task ordering, cycle/missing-dependency checks, failed-dependency propagation, output verification, health inspection and maintenance planning | Sequential execution; no autonomous background operations |
| Agent Factory | Model-designed specialist contracts; arbitrary capability strings; trusted executor builder | Model output cannot create executable handlers or expand trusted tools |
| Model adapter | OpenAI Responses structured-output adapter with bounded requests, timeout, redirect refusal and refusal/incomplete handling | Requires deployment model ID/key; no provider fallback/router or model training |
| Agent registry | SQLite persistence for definitions, task counters and audit events; executor rebinding after restart | Local SQLite; no distributed/multi-tenant registry |
| Agent memory | Scoped, versioned append-only memory with provenance, trust labels, expiry and tombstones | Local SQLite; not encrypted or a full knowledge graph |
| Tool governance | Exact-name trusted catalogue, per-agent allow-list, validators, invocation audit and approval classes | Tool catalogue must be registered by trusted application code |
| Health | Pluggable probes and maintenance planning | No scheduled monitor, alerting or background repair loop |
| Sandbox | Opt-in digest-pinned Docker runner, network disabled, non-root, no capabilities, read-only root, resource/time/output limits and approval-gated promotion | Not integrated into automated self-repair/release; host hardening and adversarial escape testing remain |
| Evidence | Immutable evidence versions and SHA-256 fingerprints; claim/evidence links, quote spans, verification history and contradiction records | Verification status records reviewer/agent decisions; it is not semantic proof |
| Scientific ingestion | Bounded CSV/TSV/JSON/XML/ZIP ingestion and manifest/checksum behavior; PDF signature gate | Not a full scientific-format catalogue or production parser-isolation service |
| Language workbench | Research Plan DSL v0.1 lexer/parser, diagnostics, bounded input and validated plan compilation/execution through injected policy-aware runner | Declarative DSL only; not a general-purpose language/compiler |
| Research runtime | Policy-enforced acquisition composition, discovery adapters and optional shared SQLite rate limiter | Retry-After/circuit-breaker/budget system, pagination and broad live connector validation remain incomplete |

## 3. Audit discrepancies and quality gaps

1. **Stale status inventory:** `docs/IMPLEMENTED_CAPABILITIES_AND_STATUS.md` still identifies an older snapshot branch/commit (`uri/research-plan-contract` / `d4384ca...`) and describes the earlier, smaller module/test inventory. It is not a reliable status report for this PR head and must be reconciled before release.
2. **PR summary test count:** The PR body stated 291 tests; exact-head logs show 292 on each supported Python version. Update the summary to 292.
3. **CI scope:** The green matrix verifies the pytest suite only. It must not be represented as production/security acceptance.
4. **Task orchestration gap (partially addressed by follow-on commits):** The initial audit found no durable task ledger. Follow-on commits add schema v3/v4 task records, idempotency, lifecycle state, cancellation, context persistence and explicit HeadAgent resume. The remaining gap is distributed/parallel scheduling, worker fencing, run summaries and automatic retry orchestration.
5. **Autonomy gap:** Health inspection and maintenance planning exist, but there is no scheduled health service or safe end-to-end self-repair/upgrade/promotion/rollback workflow.
6. **Model intelligence gap:** The adapter is real code, but a configured live model deployment, provider routing/fallback, quality evaluation and cost/budget enforcement have not been evidenced by this CI run.
7. **Security/operations gap:** Sandbox unit tests do not prove container-host hardening or escape resistance. Backup integrity checks do not replace off-site encrypted backups and tested restore drills.
8. **Research/evidence gap:** Claim records and exact citations are implemented, but semantic entailment, source independence, automated contradiction discovery, hybrid/vector retrieval and reranking remain outstanding.
9. **Language/creation gap:** DSL v0.1 is a useful first executable slice; REQ-LANG-001..014 and the broader learning/creation acceptance criteria remain in progress.
10. **CI maintenance:** GitHub runner logs warn that checkout/setup-python v4/v5 use Node 20 and are being forced onto Node 24. Review action versions and compatibility before the runner removes the compatibility path.

## 4. Next engineering sequence

The next work should be additive and requirement-traceable, in this order:

1. Reconcile the stale implementation inventory and publish a current requirement-to-code-to-test-to-CI matrix.
2. Implement durable task-run records and checkpoints (task IDs, dependency state, attempts, timestamps, bounded outputs/errors, idempotency key, cancellation state, and audit linkage), with SQLite migrations and restart/recovery tests.
3. Add bounded retry policy and explicit idempotency semantics; never retry non-idempotent external side effects automatically.
4. Add task cancellation and resumability, preserving failed/blocked states and dependency propagation.
5. Add CI quality gates (lint/static checks, dependency/security checks, coverage reporting) without skipping or weakening tests.
6. Add integration and adversarial tests for the unified runtime, tool permissions, memory poisoning, prompt injection, sandbox boundaries, and source-policy enforcement.
7. Only then connect task recovery to automated maintenance proposals and an approval-gated self-repair pipeline.

## 5. Acceptance and governance

- Keep this PR unmerged and draft until the user approves merge.
- Preserve all existing requirements and tests. Do not import ASTRA or Toonistaan constraints into URI.
- Keep research freedom broad while maintaining source rights, policy, resource and security boundaries.
- Every new capability must have a requirement ID, implementation, negative tests, migration/rollback plan where applicable, and exact-head CI evidence.
- Do not claim model training, autonomous self-repair, production readiness, or zero defects without corresponding reproducible evidence.


## 6. Follow-on implementation — durable task execution (added after initial audit)

The initial audit identified the missing durable task ledger and HeadAgent integration. The branch now contains an additive implementation:

- Agent database schema migration v3 adds `agent_task_runs` without changing existing agent/evidence migration tables.
- Durable task records store run/task IDs, action class, dependencies, owner, lifecycle state, attempt budget, output/error, cancellation request and timestamps.
- State changes use expected-state compare-and-set; illegal/stale transitions are rejected.
- Idempotency-key reuse is accepted only for an identical immutable task request; conflicting reuse is rejected.
- Process recovery marks running tasks interrupted and never replays them automatically.
- Explicit resume is bounded by attempts and rejects external-side-effect/destructive action classes.
- HeadAgent now persists tasks before execution, updates lifecycle state, marks failed dependencies blocked, records approval denials, and returns task/run IDs in AgentResult.
- Regression tests added in `tests/test_task_run_store.py` and `tests/test_head_agent_durable_tasks.py`.

**Exact-head verification:** GitHub Actions run 50603228362 on commit `09aa0abcd79d6bc57d54b580c0dfba5340beac6a` passed 306/306 tests on Python 3.11, 3.12 and 3.13. The run includes task-store migration, HeadAgent lifecycle and cooperative cancellation tests.

**Still open in the task-engine phase:** persistent run-level summaries, restartable DAG scheduler, parallel workers, worker leases/heartbeats/fencing, durable executor input/output checkpoints, and automatic retry policy. Store primitives and HeadAgent wiring are not a claim of full distributed orchestration.


## 7. Follow-on: explicit restart recovery and task-context durability

- Agent schema v4 adds `context_json`; validated executor context is now durable and participates in idempotency equality.
- `HeadAgent.resume_task(task_run_id)` explicitly resumes safe interrupted/failed/blocked tasks after checking dependency success, restores the original context and runs the task with cancellation and verification.
- Unsafe system-modifying, external-side-effect and destructive actions remain blocked from automatic replay.
- `tests/test_head_agent_resume.py` covers a process restart, executor rebinding, context restoration and successful attempt-2 completion.
- Exact-head GitHub Actions run 50603420589 passed 308/308 tests on Python 3.11, 3.12 and 3.13.

The task engine is still not a distributed scheduler: parallel DAG execution, worker leases/fencing, run-level summaries, background recovery and automatic retry orchestration remain open.
