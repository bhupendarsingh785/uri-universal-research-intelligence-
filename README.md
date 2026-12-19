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

## Initial status

This README establishes the project charter only. Runtime services, model integrations, research collectors, agents, and user interfaces are not yet implemented. Technology choices must be reconciled with the full agreed requirements before they are locked in.


## First implemented slice

The first working code slice is the Research Evidence Registry in src/uri_core/. It validates source records, preserves acquisition status and provenance metadata, stores records in SQLite, and prevents duplicate normalized source URLs from overwriting earlier records.

Install and test locally:

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

The registry is not a web crawler, dataset downloader, model trainer, or complete URI platform. See docs/RESEARCH_EVIDENCE_REGISTRY.md for scope and limitations. CI is configured for Python 3.11–3.13; a CI run must pass before this slice is marked verified.


## Guarded self-improvement

URI's approved self-improvement delivery policy is documented in `docs/SELF_IMPROVEMENT_POLICY.md`. Proposed changes are made on `uri/**` branches. The dedicated GitHub Actions workflow runs the full test suite on Python 3.11, 3.12, and 3.13, plus compilation and whitespace checks; only a successful verification opens or updates a pull request. It never merges to `main` or deploys. This automation handles safe PR delivery; autonomous research, planning, code generation, and repair remain capabilities to be implemented and evaluated.
