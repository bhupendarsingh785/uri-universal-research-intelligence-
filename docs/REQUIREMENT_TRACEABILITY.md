# Requirement Traceability — baseline

This table maps the implemented vertical slices to the current master requirements. CI verification is recorded against the latest successful workflow evidence available for the corresponding branch; a passing suite does not establish that unimplemented capabilities are complete.

| Requirement area | Current implementation | Tests | Status |
|---|---|---|---|
| Research provenance | EvidenceRecord fields: source URL, title, publisher, author, publication date, retrieval time, license label, acquisition status, metadata | Read-back and metadata preservation | Implemented; latest full CI matrix passed |
| Metadata vs full text distinction | EvidenceStatus enum and validation rules | Full-text requires content; metadata-only rejects content | Implemented; latest full CI matrix passed |
| Duplicate prevention | Conservative normalized URL uniqueness; first record is preserved | Duplicate does not overwrite original | Implemented; latest full CI matrix passed |
| Durable local storage | SQLiteEvidenceStore with parameterized SQL and transactions | File-backed and in-memory persistence tests | Implemented; latest full CI matrix passed |
| Input validation | HTTP(S) URL, credentials rejection, title and timezone validation | Invalid URL, credentials, timestamp and content tests | Implemented; latest full CI matrix passed |
| Repeatable verification | GitHub Actions matrix for Python 3.11, 3.12, 3.13 | pytest suite | Configured; successful matrix observed |
| No false completion claims | README and module documentation state explicit non-goals and limitations | Review requirement | Ongoing project rule |

## Not implemented by this slice

Web crawling/connectors, robots and license policy enforcement, full dataset downloads, semantic deduplication, source reliability scoring, search UI, model training, agent orchestration, autonomous execution, authentication/authorization, distributed storage, backup/retention controls, security scanning, and deployment remain open work. No ASTRA or Toonistaan-specific requirements are imported.

| EVD-SEARCH | Evidence metadata search | Research Evidence Registry contract | `SQLiteEvidenceStore.search`, `EvidenceRegistry.search` | Search, status filter, pagination, wildcard tests | Implemented; latest full CI matrix passed |
| EVD-QUALITY | Provenance metadata completeness | Research Evidence Registry contract | `uri_core.quality.assess_completeness` | Missing-field and complete-record tests | Implemented; latest full CI matrix passed |
| EVD-DEDUP-RACE | Concurrent-safe URL duplicate handling | SQLite evidence store | Atomic `INSERT OR IGNORE` and original-row lookup | Duplicate regression test; concurrent stress test still open | Implemented; concurrent stress coverage remains open |
| REQ-RESEARCH-CREATE-001..008 | People-friendly multi-domain research, learning, evidence synthesis, and creation | Master Requirements §3.1 | Planned: research planner/connectors, evidence synthesis, learning artifacts, creation workbench, validators | Acceptance criteria 1–8 recorded; implementation/integration tests not yet present for this full capability | **In progress — requirements confirmed and documented; not implemented or verified** |
| REQ-ACQ-001 | Bounded allow-listed research text transport | Master Requirements §3.1 and research provenance rules | `uri_core.acquisition.SourcePolicy`, `TextSourceFetcher` | Fake-transport tests for host policy, HTTPS, credentials, redirects, byte cap, content type, rate limits, timeout, decoding boundary | Implemented; latest full CI matrix passed |
| REQ-RESEARCH-CREATE-002 | Multi-topic/multi-source coordination with bounded concurrency and failure isolation | Master Requirements §3.1 | `uri_core.research.MultiTopicResearchRunner` | `tests/test_research.py`: multi-topic order, shared-source deduplication, isolated failure, invalid plans, worker bounds | Implemented; latest full CI matrix passed; not a complete Research Engine |
| SELF-IMPROVE-PR | Automatically propose self-improvements after successful verification | Master Requirements §§2, 6–8; `docs/SELF_IMPROVEMENT_POLICY.md` | `.github/workflows/self-improvement-pr.yml` | Full test suite, compileall, whitespace check across Python 3.11, 3.12, 3.13; PR job gated on all matrix jobs | Latest run 50526799977: all three matrix jobs and PR-creation job passed. Least-privilege hardening is proposed on `uri/harden-self-improvement-workflow`; pending CI verification |
