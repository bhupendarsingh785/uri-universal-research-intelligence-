# URI — Universal Research Intelligence

URI is a modular research and engineering platform for source-grounded research, persistent project memory, evidence-based reasoning, specialist-agent coordination, software building, controlled task execution and continuous verification.

## Engineering commitments

- No prototype or placeholder is presented as a completed feature.
- No duplicate module is introduced without a documented reason.
- Every capability must have requirements, acceptance criteria, implementation, tests and documentation.
- Every defect must have reproduction steps, root cause, affected component/version, fix and regression coverage.
- Failed tests are never hidden, weakened or deleted merely to obtain a green result.
- Security, privacy, provenance, source rights and least-privilege permissions are foundational.
- Research results distinguish retrieved evidence, metadata-only records and model-generated inference.
- External model/API use and costs are explicit, configurable and bounded.

## Capability areas

1. Research and source connectors
2. Persistent memory and knowledge retrieval
3. Evidence-grounded reasoning and decision records
4. Specialist agent orchestration and durable task execution
5. Software builder and isolated execution
6. Permissioned autonomous workflows
7. Automated testing, evaluation, security and performance verification

## Current verified engineering snapshot

The current candidate branch is `uri/head-agent-orchestration-v1`, PR [#9](https://github.com/bhupendarsingh785/uri-universal-research-intelligence-/pull/9), currently **open, draft and unmerged**. The latest fully verified code/CI head is `1e62a5401b6400228fc9ac2a5cd16dbcefa625d9`; exact-head CI run [50609297090](https://github.com/bhupendarsingh785/uri-universal-research-intelligence-/actions/runs/50609297090) passed all jobs, including full-history secret scanning, Python 3.11/3.12/3.13, dependency audit/Bandit and PostgreSQL 16 integration. Later commits add documentation/traceability audits; their own exact-head CI is tracked in the current verification-status document.

Implemented candidate capabilities include the Head Agent and specialist delegation, durable task lifecycle and bounded DAG execution, SQLite single-host and PostgreSQL multi-host worker queues with leases/heartbeats/fencing/recovery, OpenAI and Gemini adapters behind a policy-aware model router, immutable evidence/provenance records, semantic claim triage, approval-gated repair/rollback and a production-acceptance preflight.

**Important boundary:** CI success is not production certification. No production hosting target has been selected or deployed. Managed PostgreSQL HA/TLS/backups/failover, live credential-backed model tests, downstream side-effect idempotency, load/partition/penetration/sandbox-escape drills, production observability and disaster-recovery exercises remain environment-level gates. Model weights have not been trained or fine-tuned, and model-assisted evidence triage does not certify scientific truth.

Read [the exact-head verification status](docs/URI_CURRENT_VERIFICATION_STATUS_2026-12-20.md), [current requirement traceability](docs/URI_CURRENT_REQUIREMENT_TRACEABILITY_2026-12-20.md), [open PR consolidation audit](docs/URI_OPEN_PULL_REQUEST_CONSOLIDATION_AUDIT_2026-12-20.md), [guarded self-improvement policy](docs/SELF_IMPROVEMENT_POLICY.md), [production operations and release gates](docs/PRODUCTION_OPERATIONS_AND_RELEASE_GATES.md), [the master requirements](docs/MASTER_REQUIREMENTS.md), and [the master architecture roadmap](docs/URI_MASTER_ARCHITECTURE_AND_EXECUTION_ROADMAP.md). The older `docs/REQUIREMENT_TRACEABILITY.md` is retained as a historical snapshot.

## Quality lifecycle

For each meaningful change: define acceptance criteria, implement a complete vertical slice, run relevant static checks and tests, inspect failures, fix root causes, add regression tests, rerun affected suites and document remaining risks.

A passing test suite is evidence, not proof that a system has zero defects. URI reports verified scope and known limitations honestly.

## Install and test locally

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

Install the optional PostgreSQL driver for multi-host queue integration:

```bash
python -m pip install -e ".[dev,postgres]"
```

## Research and source permissions

The evidence registry and acquisition components preserve provenance and use bounded, allow-listed acquisition. Retrieved material is untrusted input. Source permissions, licenses, terms, data-class approvals and network egress must be configured and enforced for the deployment; a provider's public availability does not itself grant reuse rights.
