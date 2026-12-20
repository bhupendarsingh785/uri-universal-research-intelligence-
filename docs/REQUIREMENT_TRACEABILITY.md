> **Historical snapshot warning (2026-12-20):** This traceability table predates the Head Agent, durable worker, model-routing, semantic evidence and governed repair increments. Its old CI-pending statements are not current. Use [URI_CURRENT_REQUIREMENT_TRACEABILITY_2026-12-20.md](URI_CURRENT_REQUIREMENT_TRACEABILITY_2026-12-20.md) for the current candidate-branch mapping and verification evidence. The original content below is retained as history.

---

# Requirement Traceability — baseline

This table maps the first implemented vertical slice to the current master requirements. Status is deliberately conservative: code has been committed, but the test suite has not yet been observed passing in CI.

| Requirement area | Current implementation | Tests | Status |
|---|---|---|---|
| Research provenance | EvidenceRecord fields: source URL, title, publisher, author, publication date, retrieval time, license label, acquisition status, metadata | Read-back and metadata preservation | Implemented; CI pending |
| Metadata vs full text distinction | EvidenceStatus enum and validation rules | Full-text requires content; metadata-only rejects content | Implemented; CI pending |
| Duplicate prevention | Conservative normalized URL uniqueness; first record is preserved | Duplicate does not overwrite original | Implemented; CI pending |
| Durable local storage | SQLiteEvidenceStore with parameterized SQL and transactions | File-backed and in-memory persistence tests | Implemented; CI pending |
| Input validation | HTTP(S) URL, credentials rejection, title and timezone validation | Invalid URL, credentials, timestamp and content tests | Implemented; CI pending |
| Repeatable verification | GitHub Actions matrix for Python 3.11, 3.12, 3.13 | pytest suite | Configured; run not yet observed |
| No false completion claims | README and module documentation state explicit non-goals and limitations | Review requirement | Ongoing project rule |

## Not implemented by this slice

Web crawling/connectors, robots and license policy enforcement, full dataset downloads, semantic deduplication, source reliability scoring, search UI, model training, agent orchestration, autonomous execution, authentication/authorization, distributed storage, backup/retention controls, security scanning, and deployment remain open work. No ASTRA or Toonistaan-specific requirements are imported.


| EVD-SEARCH | Evidence metadata search | Research Evidence Registry contract | `SQLiteEvidenceStore.search`, `EvidenceRegistry.search` | Search, status filter, pagination, wildcard tests | Implemented; CI pending | Commits after baseline; latest Actions run pending |
| EVD-QUALITY | Provenance metadata completeness | Research Evidence Registry contract | `uri_core.quality.assess_completeness` | Missing-field and complete-record tests | Implemented; CI pending | Commits after baseline; latest Actions run pending |
| EVD-DEDUP-RACE | Concurrent-safe URL duplicate handling | SQLite evidence store | Atomic `INSERT OR IGNORE` and original-row lookup | Duplicate regression test; concurrent stress test still open | Implemented; CI pending | Latest Actions run pending |

| REQ-RESEARCH-CREATE-001..008 | People-friendly multi-domain research, learning, evidence synthesis, and creation | Master Requirements §3.1 | Planned: research planner/connectors, evidence synthesis, learning artifacts, creation workbench, validators | Acceptance criteria 1–8 recorded; implementation/integration tests not yet present for this full capability | **In progress — requirements confirmed and documented; not implemented or verified** | Master requirements commit `37091a4c28f0c3a49353a34f7680125943300460` |

| REQ-ACQ-001 | Bounded allow-listed research text transport | Master Requirements §3.1 and research provenance rules | `uri_core.acquisition.SourcePolicy`, `TextSourceFetcher` | Fake-transport tests for host policy, HTTPS, credentials, redirects, byte cap, content type, rate limits, timeout, decoding boundary | Implemented; CI verification pending | Commits `3e3723ccfc115a1a411b4371379c8124ee4c39c8` and `495a51b68ba3eb80cb57e5f39eb43ab48f1821a1` |


| REQ-RESEARCH-CREATE-002 | Multi-topic/multi-source coordination with bounded concurrency and failure isolation | Master Requirements §3.1 | `uri_core.research.MultiTopicResearchRunner` | `tests/test_research.py`: multi-topic order, shared-source deduplication, isolated failure, invalid plans, worker bounds | Implemented; latest CI verification pending | Commit adds `research.py`, `test_research.py`, and `MULTI_TOPIC_RESEARCH.md`; not a complete Research Engine |

| REQ-RESEARCH-PLAN-001 | Reviewable research task plan with goal, topics, sub-questions, candidate sources, and bounded concurrency | Master Requirements §3.1 acceptance criterion 1 | `uri_core.research_plan.ResearchPlan`, `ResearchTopic` | `tests/test_research_plan.py`: valid plans, missing fields, duplicate topics/questions, unsafe URLs, invalid worker limits, fresh mapping | Implemented on `uri/research-plan-contract`; pending CI verification; not a full planner or source-approval mechanism |


| REQ-EVD-PERSIST-001 | Persist research-run outcomes and successful acquired text with provenance | Research Plan → Runner integration | `EvidenceRegistry.ingest_research_results`, `SQLiteEvidenceStore.record_research_attempt` | `tests/test_research_persistence.py`: successful full-text linkage, blocked/network failure ledger, repeat attempt plus URL deduplication, URL mismatch rejection | Implemented; CI pending | Branch `uri/research-plan-contract`; commit `0c964a307f2d77a27b44363283d007c62704b081`; no merge/release claim |

| REQ-META-HTML-001 | Extract conservative metadata and visible text from fetched HTML without executing scripts | Research provenance and evidence normalization | `uri_core.metadata.extract_html_page`; integrated in `EvidenceRegistry.ingest_research_results` | `tests/test_metadata.py`; HTML persistence regression in `tests/test_research_persistence.py` | Implemented; CI verification pending | Branch `uri/research-plan-contract`; commits `b52b328`, `1fbaf15`, `9045742`, `98feee0`, `61cbe01` |

| REQ-DISCOVERY-SCHOLAR-001 | Discover scholarly metadata from explicitly selected Crossref, arXiv, and Europe PMC providers | Master Requirements §3, source provenance | `uri_core.discovery.CrossrefProvider`, `ArxivProvider`, `EuropePMCProvider`, `SourceDiscovery` | `tests/test_discovery.py`: JSON/Atom mapping, Europe PMC identifiers/abstract/license metadata, malformed records, query/timeout bounds, provider isolation, duplicate provider rejection | Implemented; CI run #63 passed on Python 3.11, 3.12, and 3.13; live-provider verification remains pending | Branch `uri/research-plan-contract`; commits `5b91d4d`, `2fc54ae`, `6d7e03e` |


| URI-ARCH-BASELINE-001 | Consolidated target architecture, dependency map, end-to-end research lifecycle, connector catalogue, data model, threat model, verification strategy, phased gates and risk register | `docs/URI_MASTER_ARCHITECTURE_AND_EXECUTION_ROADMAP.md` | Architecture baseline and phased execution plan | Manual consistency review; each phase still requires its own implementation and test evidence | **Planning artifact implemented; target platform not implemented** | Commit `613f5c0`; README link added in `bad9a0e` |

| REQ-POLICY-REGISTRY-001 | Fail-closed, auditable source permission records with exact-host/action scope, expiry, revocation, and license-claim separation | Master Requirements §13; docs/SOURCE_POLICY_REGISTRY.md | uri_core.source_policy.SourcePolicyRegistry; optional enforcement hook in TextSourceFetcher | tests/test_source_policy.py; acquisition policy integration regressions in tests/test_acquisition.py | Implemented; CI for exact latest head must pass before Verified; registry enforcement remains opt-in for backwards compatibility and MUST be mandatory in production wiring | Branch uri/research-plan-contract; commits ac40511, e1a69a3, f9850d9, cd8e101 |

| REQ-DISCOVERY-OPENALEX-001 | Add bounded OpenAlex Works metadata discovery with optional contact email/Bearer API key and rate-limit header provenance | Master Requirements §3; docs/SCHOLARLY_SOURCE_DISCOVERY.md | uri_core.discovery.OpenAlexProvider | tests/test_discovery.py: mapping, malformed result isolation, credential validation, bounded timeout | Implemented; CI run #84 pending for exact current adapter/test head | Branch uri/research-plan-contract; commits 124e904, b7f2b57, 4190d77 |

| REQ-POLICY-AUDIT-002 | Enforce immutable policy event history and ensure a newer host decision supersedes all older active decisions | Master Requirements §13; docs/SOURCE_POLICY_REGISTRY.md | source_policy_events SQL triggers; SourcePolicyRegistry.add | tests/test_source_policy.py: update/delete rejection and denied-review supersession | Verified; CI run #89 passed on Python 3.11, 3.12, and 3.13 for commit 3144c6a | Branch uri/research-plan-contract; commits 1772ed1, 3144c6a |


| REQ-DISCOVERY-PUBMED-001 | PubMed citation metadata discovery through NCBI E-utilities | Master Requirements §3 and scholarly source discovery | `uri_core.discovery.PubMedProvider` | `tests/test_discovery.py`: sequential ESearch/ESummary, empty-result short-circuit, PMID/DOI/author/journal/date mapping, contact/tool/API-key validation | Implemented; CI and live-provider verification pending | Branch `uri/research-plan-contract`; commits include PubMed adapter, tests, public export and documentation |


## Defect log — PubMed test import regression

| Defect | Reproduction / expected vs actual | Root cause | Fix | Regression coverage | Retest evidence |
|---|---|---|---|---|---|
| DEF-DISCOVERY-PUBMED-IMPORT-001 | GitHub Actions run #98 (push) and #99 (pull_request), commit `3f962fbdb149ba687724d22e6533df70324e9820`: four PubMed tests raised `NameError: PubMedProvider is not defined`; expected provider tests to execute. The other 164 tests passed on each Python version. | `tests/test_discovery.py` used PubMedProvider but omitted it from the module import list. | Added PubMedProvider to the explicit import list; no tests removed or weakened. Fix commit: `911b6d6dc63f1bcdb9fd9fedd8bbf19e904ad7ec`. | Existing four PubMed tests remain: sequential ESearch/ESummary mapping, empty-result short-circuit, parameter validation, and API-key/User-Agent separation. | CI run #100 is queued/in progress for Python 3.11/3.12/3.13. Mark pending until all matrix jobs complete successfully. |


| REQ-DISCOVERY-RATE-001 | Cross-worker provider request pacing using a shared durable reservation store | Scholarly source discovery; provider-specific current policy configuration | `uri_core.rate_limit.SQLiteRateLimiter`; optional injection into Crossref, arXiv, Europe PMC, OpenAlex and PubMed adapters | `tests/test_rate_limit.py`; PubMed two-request integration and invalid-limiter tests in `tests/test_discovery.py` | Implemented; exact-head CI pending. Proactive pacing only; shared Retry-After cooldown, 429 retry queue, credit budgets and pagination remain open | Commits `d98497e`, `3800300`, `a75bbe3`, `f17d39b`, `baf742a`, `c23e9b3`, `e8b08d2` |


| REQ-TASK-001..007 | Durable task records, state machine, idempotency, crash interruption, explicit safe resume and cancellation requests | Master Requirements §18 | `SQLiteAgentStore`: schema v3 `agent_task_runs`; `create_task_run`, `transition_task_run`, `recover_interrupted_task_runs`, `resume_task_run`, `request_task_cancellation` | `tests/test_task_run_store.py`: persistence, idempotency, transition rejection, retry accounting, crash recovery, side-effect replay denial, cancellation, JSON/bounds and filtering | **Verified for durable task ledger, HeadAgent lifecycle integration and cooperative cancellation on commit `09aa0abcd79d6bc57d54b580c0dfba5340beac6a`: 306/306 passed on Python 3.11, 3.12 and 3.13 (run 50603228362). Parallel/restartable DAG scheduling and distributed worker fencing remain open.** | Branch `uri/head-agent-orchestration-v1`; commits `c8fbb66`, `35dd81b` |


## Defect log — agent task schema migration expectation

| Defect | Reproduction / expected vs actual | Root cause | Fix | Regression coverage | Retest evidence |
|---|---|---|---|---|---|
| DEF-TASK-MIGRATION-ASSERT-001 | First task-engine CI run 50602979349 on Python 3.12: 302 passed, 1 failed. Existing shared-database test expected agent schema migrations `[1, 2]`; actual was `[1, 2, 3]` after the additive task-run migration. | Test expectation had not been updated to include the newly required additive schema v3 migration; runtime migration itself created the expected task-run table. | Updated the assertion to `[1, 2, 3]`; no tests removed or skipped. Fix commit `e855a5a`. | Existing shared agent/evidence DB namespace-isolation test plus the new task-store and HeadAgent durable lifecycle tests. | Resolved by commit `e855a5a`; final task-engine CI run 50603092247 passed on all three versions (305/305 each), including the corrected shared-database migration assertion. |


| REQ-TASK-008..009 | HeadAgent persists each planned task and supports explicit restart recovery with original validated input context and dependency checks | Master Requirements §18 | `HeadAgent.execute`, `HeadAgent.resume_task`, SQLite schema v4 `context_json`, `TaskCancellationToken` | `tests/test_head_agent_durable_tasks.py`, `tests/test_head_agent_resume.py`, `tests/test_task_run_store.py` | **Verified:** exact-head CI run 50603420589, 308/308 on Python 3.11/3.12/3.13. Recovery is explicit; unsafe action classes remain denied. | Commit `f14526636d9296ed2c1962f46290e23b714109e9`; task context schema v4 |
