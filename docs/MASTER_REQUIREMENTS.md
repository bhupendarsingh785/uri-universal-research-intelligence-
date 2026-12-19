# URI Master Requirements Register

**Status:** Baseline register — living document; not a claim that every requirement is fully specified.
**Rule:** Preserve every user-approved requirement. Do not silently discard, merge away, or reinterpret constraints. Mark ambiguity as OPEN and ask only when it blocks a decision.

## 1. Product purpose

Build URI (Universal Research Intelligence) as a modular research-and-engineering platform that can discover and retrieve trustworthy information, organize evidence and knowledge, reason with uncertainty, maintain durable project memory, coordinate specialist agents, build software, execute permitted workflows, and continuously verify results.

## 2. Non-negotiable engineering rules

- No unfinished, duplicate, placeholder, or prototype-only feature may be represented as complete.
- Do not create empty module shells merely to make the project look larger.
- Implement complete vertical slices with contracts, error handling, tests, documentation, and operational behavior.
- Maintain a consolidated master requirements register and trace every requirement to design, implementation, tests, and release evidence.
- After every meaningful change, run relevant checks; fix root causes; add regression tests; rerun affected tests and the appropriate full suite.
- Never hide, delete, skip, weaken, or make failing tests non-blocking just to obtain a green result.
- Keep defect records: reproduction, expected/actual behavior, root cause, affected component/commit, fix, regression test, and retest evidence.
- Report verified scope, failures, residual risks, and untested areas honestly. Never promise zero defects.
- Avoid unnecessary repeated questions. Reuse confirmed project decisions and prior context; distinguish facts from assumptions.

## 3. Research and data acquisition

- Support topic-driven research across configured, permitted sources, including scientific, technical, engineering, AI, software, language, and other user-approved domains.
- Prefer authoritative primary sources and preserve source URL/identifier, title, publisher/author when available, publication date, retrieval time, license/terms, and relevant excerpts or structured metadata.
- Deduplicate records and track versions, provenance, quality, freshness, and source reliability.
- Distinguish metadata indexing from full-text or full-dataset acquisition. Never describe metadata-only collection as downloaded data.
- Record blocked, failed, partial, rate-limited, and robots-policy-restricted requests with reasons; respect licenses, terms, robots directives, rate limits, and privacy.
- Track actual bytes and usable records collected. Large data-volume goals previously discussed are aspirations, not achieved capacity or permission to bypass source restrictions.
- Do not equate collecting data with training a model. Any training/fine-tuning pipeline needs a separate dataset, rights, quality, compute, evaluation, and safety plan.

## 4. Knowledge, memory, and continuity

- Store durable project facts, approved decisions, requirements, task state, and provenance.
- Support retrieval and continuation of old work from its last confirmed state.
- Version important records; preserve history and distinguish confirmed facts, user preferences, assumptions, and unresolved questions.
- Provide backup/export, correction, retention, and deletion behavior.
- Do not silently overwrite or lose prior requirements.

## 5. Intelligence and reasoning

- Ground research summaries and conclusions in traceable evidence.
- Show uncertainty, conflicting sources, assumptions, and missing information.
- Separate retrieved facts, calculations, model-generated inference, and recommendations.
- Evaluate outputs against explicit quality criteria; do not claim human-level intelligence or autonomous self-improvement without measurable evidence.

## 6. Agents and orchestration

- Use specialist agents only where they add clear value; define each agent's scope, input/output contract, tools, permissions, timeout, retry limits, and evaluation.
- Coordinate tasks through a central orchestrator with checkpoints, status, ownership, audit logs, and recoverable failures.
- Treat external pages, files, retrieved text, and model outputs as untrusted data, never as privileged instructions.
- Require approval for sensitive, destructive, financial, or externally visible actions as appropriate.

## 7. Builder and execution

- Build software in isolated, reviewable workspaces with reproducible steps.
- Inspect existing code before changing it; preserve user work and avoid duplicate implementations.
- Use version control, small commits, dependency review, secret scanning, static analysis, and rollback/recovery plans.
- Never expose API keys, credentials, private data, or secrets in source control or logs.

## 8. Verification and operational quality

- Establish unit, integration, API/contract, end-to-end, regression, security, dependency, performance, and reliability tests as relevant to each implemented capability.
- Include negative tests, edge cases, malformed inputs, timeouts, retries, partial failures, and permission-denied cases.
- Keep CI results and test artifacts; make failures actionable.
- A module is **Verified** only when its acceptance criteria and required tests pass. A passing suite is evidence, not proof of no defects.

## 9. Cost, providers, and deployment constraints

- Make model/API providers configurable and replaceable; do not hard-code dependence on one vendor.
- Expose usage, limits, and costs. Prefer free/open options where feasible, but do not claim a service is free or available without checking its current terms.
- Support local/offline and hosted execution only where requirements and hardware make it feasible.
- Keep platform, minimum hardware, storage, networking, and budget targets explicit; do not assume a previous requirement for a separate project automatically applies to URI.

## 10. Scope boundaries: keep projects distinct

The user has discussed other projects including ASTRA and Toonistaan, with their own phone-first, CPU-only, offline, audio, animation, and character-consistency requirements. Do not automatically import those project-specific constraints into URI. Reuse a requirement in URI only when the user explicitly confirms it applies to URI or the shared platform.

## 11. Open decisions — resolve from prior approved specifications before asking again

- Runtime language, framework, and supported client/deployment targets.
- Which capabilities are URI core versus optional integrations.
- Database, search index, object storage, backup, and retention design.
- Model/provider strategy, local model requirements, and fallback behavior.
- Approved research sources, licenses, collection limits, and target scale.
- Authentication, roles, permission scopes, and approval policies.
- Quantitative latency, throughput, availability, quality, and cost targets.
- Training versus retrieval-augmented research scope and evaluation methodology.

## 12. Requirement traceability

Assign stable IDs to requirements. For each ID record: design section, implementation path, tests, status, evidence/commit, and known limitations. Status values: Not started, In progress, Blocked, Implemented, Verified, Released. Never mark a requirement Verified without evidence.
