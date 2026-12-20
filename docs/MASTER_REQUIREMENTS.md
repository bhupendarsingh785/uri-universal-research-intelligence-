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


## 3.1 Confirmed requirement — people-friendly, multi-domain research and creation

**User-confirmed product requirement (2026-12-20):** URI must help people learn, research, and create useful new things—not merely collect or summarize information. It must support the user and other people with different goals, skill levels, and workflows.

- **REQ-RESEARCH-CREATE-001 — Friendly research experience:** Provide clear, approachable workflows that let beginners and advanced users ask questions, define goals, explore unfamiliar subjects, and understand results. Explain technical terms and offer progressively deeper detail without hiding uncertainty.
- **REQ-RESEARCH-CREATE-002 — Multi-domain and multi-technology research:** Research any technology or knowledge domain within configured lawful and technically supported sources. Support multiple topics and multiple independent sources in one coordinated research task, including parallel collection where source limits, rate limits, and available resources permit.
- **REQ-RESEARCH-CREATE-003 — Evidence synthesis:** Compare and connect findings across sources and disciplines; preserve citations, provenance, dates, licensing/terms, contradictions, confidence, and missing evidence. Clearly separate sourced facts, calculations, hypotheses, and model-generated suggestions.
- **REQ-RESEARCH-CREATE-004 — Learning and knowledge building:** Turn research into understandable learning paths, explanations, glossaries, structured notes, concept maps, and reusable knowledge collections. Track what is known, uncertain, disputed, or not yet researched. Do not claim that reading or indexing data has trained a model.
- **REQ-RESEARCH-CREATE-005 — Creation tools:** Help users create new outputs from their own goals and evidence, such as original programming languages or domain-specific languages, syntax and grammars, software, tools, workflows, experiments, technical designs, documentation, educational material, and research proposals. Generated work must be inspectable, editable, testable, and accompanied by assumptions, source references, limitations, and validation steps appropriate to the output.
- **REQ-RESEARCH-CREATE-006 — End-to-end creation verification:** For generated code, language tooling, or other executable artifacts, provide complete specifications, implementation, tests, examples, error handling, and reproducible verification before calling the result complete. Do not label a sketch, scaffold, prototype, or untested output as finished.
- **REQ-RESEARCH-CREATE-007 — User control and safety:** Users control goals, saved knowledge, data sources, and whether generated work is executed or shared. Respect source terms, licenses, privacy, security boundaries, budgets, and approval requirements. Treat retrieved content as untrusted input.
- **REQ-RESEARCH-CREATE-008 — Extensible capability:** Design domain connectors, research methods, creation tools, and model providers as replaceable, documented components with explicit contracts and tests. Do not claim support for every technology until the relevant connector or capability has been implemented and verified.

### Acceptance criteria for REQ-RESEARCH-CREATE

1. A user can start a research task in plain language, specify several topics/domains, and receive a task plan showing sources, sub-questions, limits, and expected outputs.
2. The system can collect from more than one configured source, record successes and failures separately, deduplicate safely, and retain provenance for every accepted item.
3. A synthesis result links claims to evidence and explicitly reports conflicts, uncertainty, stale or missing data, and source restrictions.
4. A user can turn a research collection into at least one structured learning artifact and one editable creation artifact; each has a defined output contract and its own tests or validation checklist.
5. The system can generate a new language/tool specification and a small working implementation as a future acceptance scenario; completion requires parser/validator tests, examples, negative cases, and reproducible execution—not just generated text.
6. Permission-denied, rate-limited, unavailable, malformed, and unsafe source/output cases fail safely and remain visible in the task report.
7. User-facing documentation explains how to start, inspect, edit, export, and verify research and creation work.
8. CI and integration evidence is attached to each delivered capability. Every acceptance criterion remains In progress until evidence is recorded.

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

## 13. Source policy and rights governance (P0)

- URI MUST deny acquisition by default unless a current, explicit, operator-reviewed policy authorizes the exact host and requested action.
- Metadata discovery, robots directives, public availability, and provider-reported license labels MUST NOT be interpreted as legal permission.
- Policy scope MUST distinguish metadata, full-text, and dataset actions; permission for one action MUST NOT imply permission for another.
- Each policy decision MUST retain provider, normalized exact host, terms URL, review time, expiry, reviewer, decision, permitted actions, permission basis, attribution obligation, and untrusted provider license claim.
- Policies MUST support revocation with an append-only event history; expired, future-dated, denied, revoked, or missing policies MUST fail closed.
- Acquisition MUST consult the policy registry before network activity when registry enforcement is configured. Production deployments MUST make registry enforcement mandatory and add network egress restrictions.
- Policy evaluation is an operational control, not legal advice or an automated license determination.


## 3.2 Advanced language and technology creation requirements

The following stable requirements extend REQ-RESEARCH-CREATE-005/006. They are not implementation claims; detailed contracts and gates are in `docs/URI_LANGUAGE_AND_TECHNOLOGY_CREATION_WORKBENCH.md`.

- **REQ-LANG-001..014:** URI must be designed to research, specify, implement, execute, test, reject, repair, document and maintain original programming languages and DSLs, including compiler/interpreter/runtime/toolchain paths and domain-specific technologies.
- A language proposal is not a working language. A parser is not a compiler. A passing example is not proof of semantic correctness. Every artifact must display its release level and verified scope.
- Support general-purpose, systems, scripting, embedded, scientific, AI/ML, data, robotics, simulation, graphics, hardware-description, query, workflow, policy, parallel and accelerator-oriented language categories through independently verified implementations; do not claim all categories supported in advance.
- Research existing language designs, official specifications, academic literature, standards, prior art, toolchain licenses and security guidance before proposing novelty. Novelty is a claim to investigate, not something a model can guarantee.
- Define grammar, semantics, types, memory/ownership, concurrency, modules, errors, FFI, IR, backend and runtime contracts as applicable.
- Choose an interpreter/VM, LLVM, MLIR, WebAssembly, transpiler or other backend per evidence and workload; do not force one backend on every language.
- Require self-adversarial validation: negative/boundary tests, fuzzing, property/metamorphic tests, differential compiler/interpreter tests, IR verification, security isolation, benchmarks and regression corpus.
- Generated code/build scripts must run in disposable least-privilege sandboxes with filesystem/network/process/resource controls and secret isolation.
- Agents may propose patches and prepare PRs, but protected-branch writes, test deletion/weakening, releases, deployments and destructive/external actions require explicit approval.
- A defect must be reproduced, root-caused, fixed, retained as a regression test and retested. Failed candidates are rejected or quarantined, not silently promoted.
- Data collection, retrieval, model inference, fine-tuning and pretraining remain distinct. Creating a language does not mean URI has trained its underlying model.

See `docs/URI_LANGUAGE_AND_TECHNOLOGY_CREATION_WORKBENCH.md` for REQ-LANG-001..014 definitions, minimum vertical slice, release levels and acceptance gates.
