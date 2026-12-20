# URI — Universal Research Intelligence

URI is a planned modular research and engineering platform for source-grounded research, persistent project memory, evidence-based reasoning, specialized agent coordination, software building, controlled task execution, and continuous verification.

## Engineering commitments

- No prototype or placeholder is presented as a completed feature.
- No duplicate module is introduced without a documented reason.
- Every capability must have requirements, acceptance criteria, implementation, tests, and documentation.
- Every defect must have reproduction steps, root cause, affected component, fix, and regression coverage.
- Failed tests are never hidden, weakened, or deleted merely to obtain a green result.
- Security, privacy, provenance, and least-privilege permissions are foundational.
- Research results must distinguish retrieved evidence, metadata-only records, and model-generated inference.
- External model/API use and its costs must be explicit and configurable.

## Planned capability areas

1. Research and source connectors
2. Persistent memory and knowledge retrieval
3. Evidence-grounded reasoning and decision records
4. Specialized agent orchestration
5. Software builder and isolated execution
6. Permissioned autonomous workflows
7. Automated testing, evaluation, security, and performance verification

## Quality lifecycle

For each meaningful change: define acceptance criteria, implement one complete vertical slice, run relevant static checks and tests, inspect failures, fix root causes, add regression tests, rerun affected suites, and document remaining risks.

A passing test suite is evidence, not proof that a system has zero defects. URI will report verified scope and known limitations honestly.

## Master execution and verification control plan

The active stage-by-stage execution baseline, research rules, exit gates, security controls, and verification checklist are maintained in [`docs/URI_MASTER_EXECUTION_CONTROL_PLAN.md`](docs/URI_MASTER_EXECUTION_CONTROL_PLAN.md). This is a control plan, not a claim that the planned stages are implemented.

## Master architecture and execution map

The complete target architecture, dependency map, research lifecycle, connector catalogue, data model, threat model, testing strategy, phased delivery gates, and risk register are maintained in [`docs/URI_MASTER_ARCHITECTURE_AND_EXECUTION_ROADMAP.md`](docs/URI_MASTER_ARCHITECTURE_AND_EXECUTION_ROADMAP.md). This is a target-state plan; it does not imply that every listed subsystem is implemented.

## Current implementation status

The repository contains an early Python core: validated evidence records, SQLite persistence and metadata search, bounded allow-listed HTTPS text acquisition with DNS/IP pinning, multi-topic fetch coordination, validated research plans, a plan execution bridge, a durable research-attempt ledger, conservative HTML metadata extraction, scholarly metadata discovery (Crossref, arXiv, Europe PMC, OpenAlex), and a source-policy registry with scoped approvals, expiry and revocation. These are implemented code paths, not a complete research product. Production-mandatory policy wiring, network egress isolation, live provider validation, PubMed/HEPData/NASA/NIST/Materials Project connectors, PDF/scientific dataset ingestion, retrieval, evidence synthesis, model training, agent orchestration, user interfaces, and production operations remain incomplete. See `docs/IMPLEMENTED_CAPABILITIES_AND_STATUS.md`, `docs/REQUIREMENT_TRACEABILITY.md`, and `docs/URI_MASTER_ARCHITECTURE_AND_EXECUTION_ROADMAP.md` for verified scope and remaining gates.


## First implemented slice

The first working code slice is the Research Evidence Registry in src/uri_core/. It validates source records, preserves acquisition status and provenance metadata, stores records in SQLite, and prevents duplicate normalized source URLs from overwriting earlier records.

Install and test locally:

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

The registry is not a web crawler, dataset downloader, model trainer, or complete URI platform. See docs/RESEARCH_EVIDENCE_REGISTRY.md for scope and limitations. CI is configured for Python 3.11–3.13; a CI run must pass before this slice is marked verified.

## Source permissions and acquisition safety

URI now includes an auditable source-policy registry (docs/SOURCE_POLICY_REGISTRY.md) that separates provider license claims from explicit operator-reviewed permission, scopes approval to metadata/full-text/dataset actions, expires and revokes approvals, and fails closed. Production wiring must make this registry mandatory and apply network egress restrictions; the optional compatibility hook is not production certification.



## Master execution and verification control

The evidence-based repository audit snapshot (inventory, test-module counts, verified boundaries, CI evidence and open release blockers) is recorded in [`docs/URI_REPOSITORY_AUDIT_2026-12-20.md`](docs/URI_REPOSITORY_AUDIT_2026-12-20.md). The complete dependency-ordered execution controls are in [`docs/URI_MASTER_EXECUTION_CONTROL_PLAN.md`](docs/URI_MASTER_EXECUTION_CONTROL_PLAN.md). These documents describe current gaps; they do not claim the full target platform is implemented.


## Language and technology creation

URI's target scope includes a dedicated Language & Technology Creation Workbench for researching, designing, implementing and validating original programming languages, DSLs, compilers, interpreters, runtimes and domain-specific tools. Its engineering contract is documented in [URI_LANGUAGE_AND_TECHNOLOGY_CREATION_WORKBENCH.md](docs/URI_LANGUAGE_AND_TECHNOLOGY_CREATION_WORKBENCH.md). This is a target specification only: the current audited source tree does not yet contain a compiler/language workbench, and no such capability is claimed as implemented.
