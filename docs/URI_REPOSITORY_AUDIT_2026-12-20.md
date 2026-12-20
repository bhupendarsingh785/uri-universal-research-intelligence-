> **Historical audit snapshot (2026-12-20):** This audit records an earlier repository/PR state and should not be used as the latest capability or CI inventory. For current exact-head status and requirement mapping, see [URI_CURRENT_VERIFICATION_STATUS_2026-12-20.md](URI_CURRENT_VERIFICATION_STATUS_2026-12-20.md) and [URI_CURRENT_REQUIREMENT_TRACEABILITY_2026-12-20.md](URI_CURRENT_REQUIREMENT_TRACEABILITY_2026-12-20.md). Original findings and history are retained below.

---

# URI Repository Audit Snapshot — 2026-12-20

**Purpose:** Evidence-based snapshot of the previously implemented URI repository. This is an audit record, not a claim that URI is complete.

## Repository baseline

- Repository: `bhupendarsingh785/uri-universal-research-intelligence-`
- Audited baseline: `main` at merge commit `7bfa4429df69edb209aef779fcccfbc2be8586d5`
- Package: `uri-core` 0.1.0
- Python: `>=3.11`
- Runtime dependencies declared: none
- Development dependency: pytest
- Source modules: 13 files (12 implementation modules plus package exports)
- Test modules: 11
- Documentation files: 10
- GitHub Actions workflows: 1 (`.github/workflows/ci.yml`)

## Existing implementation — confirmed present in code

| Area | Files | Current boundary |
|---|---|---|
| Evidence domain model | `models.py` | Metadata/full-text/structured-data enum; structured-data payload contract is not implemented |
| SQLite evidence and attempt persistence | `store.py`, `service.py` | Local SQLite, normalized-URL uniqueness, attempt ledger; no full schema migration/version model |
| Acquisition transport | `acquisition.py` | Bounded HTTPS text fetch, exact host allow-list, DNS answer validation/IP pinning, redirect refusal; registry hook remains optional |
| Research planning and execution | `research_plan.py`, `plan_runner.py`, `research.py` | Validated plans, bounded multi-topic fetch, per-source failure isolation; no autonomous research decomposition or synthesis |
| HTML extraction | `metadata.py` | Conservative HTML metadata/text extraction; not a general scientific-document parser |
| Evidence metadata quality | `quality.py` | Completeness assessment only; not scientific truth or source credibility |
| Source permission registry | `source_policy.py` | Scoped operator-reviewed decisions, expiry, revocation and event history; no mandatory production composition root verified |
| Scholarly metadata discovery | `discovery.py` | Crossref, arXiv, Europe PMC, OpenAlex, PubMed; metadata only, not full text or datasets |
| Shared provider pacing | `rate_limit.py` | SQLite request-slot reservation; not a full cooldown/retry/credit-budget/circuit-breaker system |

## Test inventory

The 11 test modules contain **119 named test functions** in the audited `main` snapshot:

| Test module | Named test functions |
|---|---:|
| `test_acquisition.py` | 23 |
| `test_discovery.py` | 26 |
| `test_evidence_registry.py` | 24 |
| `test_metadata.py` | 3 |
| `test_plan_runner.py` | 4 |
| `test_rate_limit.py` | 7 |
| `test_research.py` | 6 |
| `test_research_persistence.py` | 5 |
| `test_research_plan.py` | 4 |
| `test_source_policy.py` | 10 |
| `test_store_hardening.py` | 7 |
| **Total** | **119** |

This is a count of named test functions, not the number of parametrized test cases executed. The inspected test files contain no `pytest.mark.skip` or `pytest.mark.xfail` markers. This inspection does not prove that every requirement is adequately tested.

## CI evidence

The sole inspected workflow installs `.[dev]` and runs `python -m pytest` on Python 3.11, 3.12 and 3.13. It does not configure separate lint, type-check, coverage threshold, dependency audit, secret scan, SBOM, security test, live integration, or performance jobs.

- Main merge commit `7bfa4429df69edb209aef779fcccfbc2be8586d5`: GitHub Actions run #131 completed successfully across Python 3.11/3.12/3.13.
- Master-plan PR #4 exact head `f1f501affadc1293898b201e22ab05c5c0257d89`: run #144 completed successfully. This is documentation-branch CI evidence, not full platform acceptance.

## Confirmed gaps / release blockers

1. **No complete production composition root:** the source-policy registry can be omitted from `TextSourceFetcher`; production-wide mandatory enforcement and no-bypass wiring have not been demonstrated.
2. **Discovery network boundary:** adapters previously used default `urllib` behavior, including implicit redirects. A separate hardening change is underway in PR #5 to refuse redirects by default. DNS pinning and centralized outbound egress governance for discovery remain open.
3. **Structured-data model gap:** `STRUCTURED_DATA` is an enum value but the record/store contract does not yet model dataset manifests, object references, schema versions, checksums, or partial/quarantined states.
4. **Evidence versioning:** normalized URL uniqueness preserves the first record but cannot represent revisions at the same URL, content hashes, identifier equivalence or mirror relationships.
5. **Mutable metadata:** the frozen dataclass has a mutable dictionary and nested JSON structures; deep immutability/defensive-copy behavior is not implemented.
6. **Database migrations:** initialization uses `CREATE TABLE IF NOT EXISTS`; a versioned migration/rollback and old-database compatibility lifecycle has not been demonstrated.
7. **Reproducibility:** service persistence uses an internally generated wall-clock timestamp; injected clock/task-run identity is not yet a public contract.
8. **Failure observability:** generic runner errors refer to protected logs; structured, correlated, redacted operational logging is not demonstrated by the inspected package.
9. **Provider resilience:** shared pacing exists, but shared Retry-After cooldown, bounded retry scheduling, jitter, provider credit budgets, circuit breaking and pagination remain incomplete.
10. **Parser limits:** HTML extraction has no independent input-size/CPU budget; PDF/XML/CSV/TSV/JSON/ZIP/scientific parsers, isolation and quarantine are not implemented.
11. **Testing/quality pipeline:** the sole workflow runs pytest; static analysis, typing, dependency/secret scanning, coverage, integration/live tests, performance and security suites are not configured.
12. **Product-level capabilities:** hybrid retrieval, vector/structured indexes, claim-level citations, contradiction checking, calibrated uncertainty, knowledge graph, persistent user memory, learning/creation workbench, DSL builder, permissioned agent runtime, identity/UI, deployment, backup/restore operations and training are not implemented as complete vertical slices.

## Scope not to misrepresent

- Scholarly connectors currently discover metadata; this is not a full text or dataset acquisition claim.
- Collection is not model training.
- The current repository is an early Python core, not a large-model training platform or production-ready autonomous research system.
- The ambitious future requirements remain in `docs/MASTER_REQUIREMENTS.md` and `docs/URI_MASTER_ARCHITECTURE_AND_EXECUTION_ROADMAP.md`; they must remain traceable and must not be silently removed.

## Audit completion state

**Stage 0: In progress.** The inventory and first source/test review are complete enough to identify the above gaps, but full line-by-line semantic review, public API contract mapping, all requirement-ID mapping, schema migration analysis, workflow/dependency security review, and end-to-end acceptance design remain open. No claim is made that all code has been proven correct.


## Addendum — 2026-12-20 follow-up verification

### Language & Technology Creation Workbench
- Added target specification `docs/URI_LANGUAGE_AND_TECHNOLOGY_CREATION_WORKBENCH.md`.
- Added REQ-LANG-001..014 to `docs/MASTER_REQUIREMENTS.md` and a traceability row in `docs/REQUIREMENT_TRACEABILITY.md`.
- Linked the workstream from README and the master execution control plan.
- The latest audited branch tree still has no compiler, interpreter, parser-generator or language-runtime implementation. This is a specification/requirements addition, not a working capability.

### Latest PR #4 head CI
- Branch: `uri/master-execution-control-plan`
- Exact head: `3669d894b284613a7a2b8e29242878c948f9d323`
- GitHub Actions run #163 completed successfully on Python 3.11, 3.12 and 3.13.
- This branch's currently active workflow only installs the package/dev dependencies and runs pytest. It does not include the enhanced compileall, pip check and wheel-build gates described in PR #6.
- Run #163 verifies this documentation branch's current CI workflow; it does not verify unimplemented product capabilities or complete platform acceptance.

### Open change sets (not merged)
- PR #4: master execution plan and additive language-workbench specification; open draft.
- PR #5: discovery redirect hardening; open draft; its security scope remains limited to refusing implicit redirects.
- PR #6: CI hardening; open draft; run #156 (push) and #157 (pull_request) passed Python 3.11/3.12/3.13 with compileall, pip check, 189 pytest cases and wheel build.
- No PR was merged during this follow-up. Main branch remains the previous merged baseline until the owner explicitly approves integration.

### Confirmed engineering caution
The current source still has an `EvidenceRecord` frozen dataclass containing a mutable metadata dictionary; the SQLite store serializes that mapping directly. A safe deep-immutability change needs a compatible JSON thaw/serialization contract and dedicated nested-mutation tests. It is retained as an open finding rather than changed without a complete regression review.
