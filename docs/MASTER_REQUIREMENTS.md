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


## 14. Head Agent, Agent Factory, and system stewardship (P0)

**User-confirmed additive requirement (2026-12-20):** URI must have a highly capable central Head Agent (Chief Intelligence Orchestrator) that can coordinate, maintain, improve, and manage the complete URI system, and can create specialist agents for any task or domain. This extends—not replaces—every existing requirement.

- **REQ-HEAD-001 — Chief orchestration:** A single logical Head Agent MUST understand user goals, inspect system/task state, decompose work, prioritize, delegate, coordinate, verify, and report outcomes across URI subsystems.
- **REQ-HEAD-002 — Open-ended agent creation:** The Head Agent MUST be able to create specialist agents for arbitrary user goals, domains, tools, and workflows. Do not impose a closed capability taxonomy or arbitrary research/topic ceiling. Capability strings and agent contracts MUST be extensible.
- **REQ-HEAD-003 — Agent lifecycle and registry:** Every agent MUST have a stable identity, purpose, capability contract, version, tools, scoped permissions, health/state, task history, evaluation results, and retirement/rollback history.
- **REQ-HEAD-004 — System stewardship:** The Head Agent MUST monitor subsystem health, detect regressions and failures, inspect logs and evidence, coordinate maintenance, and prepare repair/upgrade proposals.
- **REQ-HEAD-005 — Verified self-improvement:** Agents may research, design, create, test, and propose improvements broadly. Code/system changes MUST pass isolated validation, regression/security tests, backup/checkpoint and rollback planning before promotion. Failed candidates MUST be rejected or quarantined.
- **REQ-HEAD-006 — Memory and continuity:** Preserve task plans, decisions, architecture, evidence, agent definitions, execution history, defects, fixes, and lessons with provenance, versioning, retention and recovery controls.
- **REQ-HEAD-007 — Model/provider independence:** The Head Agent MUST use replaceable reasoning/model adapters and structured contracts; no single model provider may be the only control-plane dependency.
- **REQ-HEAD-008 — Measurable intelligence:** Evaluate planning quality, task completion, evidence/citation correctness, tool reliability, cost, latency, recovery success, and regression rate. Do not claim perfect or human-level intelligence without reproducible measurements.
- **REQ-HEAD-009 — User authority and system integrity:** Preserve user goals and broad research/creation freedom. Require explicit approval for irreversible/destructive actions, protected production mutation, secret/credential changes, external side effects, releases and deployments. Maintain audit logs, least-privilege tool scopes, resource controls, backups and rollback.
- **REQ-HEAD-011 — Scoped tool execution:** Every specialist tool call MUST pass through an exact-name registered tool contract, per-agent allow-list, input/output validation, auditable invocation, and action-class approval policy. Tool handlers MUST NOT be dynamically created from untrusted model output.
- **REQ-HEAD-012 — Agent identity and delegated authority:** Each agent MUST have a distinct identity; sub-agent authority MUST be no broader than the delegating agent's authority. Credentials MUST be short-lived, revocable, and scoped to the task/tool where supported.
- **REQ-HEAD-010 — Honest autonomy status:** Distinguish implemented orchestration from an LLM planner, background autonomy, persistent memory, sandboxed code execution, and autonomous production maintenance. Each capability needs its own implementation and acceptance evidence.

### Head Agent acceptance gates

1. User can issue a broad goal and receive a versioned task graph with owners, dependencies, budgets, risks and measurable acceptance criteria.
2. Head Agent can create and register a new specialist with a previously unseen capability string, then route a matching task to it.
3. Specialist execution has typed inputs/outputs, timeouts, cancellation, audit events, error states and independent verification. Tool invocation is exact-name, per-agent allow-listed and validated.
4. The Head Agent can inspect health and task outcomes and prepare a reproducible repair proposal; failed agents/candidates are quarantined and can be diagnosed or rolled back.
5. No arbitrary domain allow-list blocks research, learning or artifact creation; only specific risky actions are approval-gated.
6. System mutation cannot bypass backups/checkpoints, isolated tests, regression checks, audit and rollback policy.
7. Evaluation reports measurable success/failure, evidence quality, latency, resource use and cost; no “perfect intelligence” assertion without evidence.
8. Agent definitions, memory and audit history survive restart after durable persistence is implemented and tested.


## 15. Capability breadth and proportional safeguards (P0)

**User-confirmed principle:** URI must not impose arbitrary limits on research, learning, technology exploration, agent creation, or creation work merely in the name of safety. Capability breadth is a core product objective.

- **REQ-CAPABILITY-001 — Open-ended domain support:** Do not use a closed domain allow-list for research questions, learning topics, specialist-agent capability names, or user-requested creation tasks.
- **REQ-CAPABILITY-002 — No artificial capability ceiling:** New scientific, technical, creative, and engineering domains can be explored and new specialists can be designed without requiring the domain to have been anticipated in advance.
- **REQ-CAPABILITY-003 — Proportional safeguards:** Apply controls to concrete actions and risks (for example unauthorized access, destructive writes, secret exposure, unsafe execution, source-rights violations, or irreversible external side effects), not blanket suppression of a topic or legitimate research domain.
- **REQ-CAPABILITY-004 — Preserve user intent:** When a safeguard is required, keep safe research, explanation, simulation, design, and offline validation available; explain the specific action boundary and offer the closest safe execution path.
- **REQ-CAPABILITY-005 — Integrity-first autonomy:** Broad exploration and agent creation must coexist with auditability, least-privilege tools, backups, isolated execution, independent tests, rollback and explicit approval for protected production actions.

## 16. Versioned evidence and claim-level synthesis (P0)

- **REQ-EVIDENCE-001 — Immutable revisions:** Evidence updates MUST append a versioned snapshot with content fingerprint and provenance; prior versions MUST remain retrievable.
- **REQ-EVIDENCE-002 — Claim-level citations:** Every synthesized claim intended to be source-backed MUST link to exact evidence record/version and, where available, a precise quote/span.
- **REQ-EVIDENCE-003 — Verification traceability:** Verification decisions MUST record verifier identity, status, rationale and time. A claim MUST NOT be marked verified without supporting evidence; unresolved contradictions MUST remain visible and block verified status.
- **REQ-EVIDENCE-004 — Distinguish claim classes:** Facts, inferences, calculations, hypotheses and recommendations MUST be explicitly distinguished.
- **REQ-EVIDENCE-005 — No truth-by-label:** A verification status or model confidence score is not proof of scientific truth. Semantic entailment, source independence, uncertainty and contradiction evaluation require measured, separately tested methods.


## 17. Advanced language and technology creation requirements (P0)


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


## 18. Durable task execution and recovery (P0)

- **REQ-TASK-001 — Durable task ledger:** Persist each task before execution with run/task identity, goal, capability, action class, dependencies, owner, state, attempts, timestamps, bounded output/error, and audit linkage.
- **REQ-TASK-002 — Atomic lifecycle:** Enforce explicit state transitions with compare-and-set semantics. Concurrent or stale transitions MUST fail closed.
- **REQ-TASK-003 — Idempotency:** Support caller-supplied idempotency keys. Reuse is permitted only when the immutable task request matches exactly; key reuse for a different request MUST be rejected.
- **REQ-TASK-004 — Crash recovery:** Detect tasks left running after process interruption and mark them interrupted. Never replay them automatically.
- **REQ-TASK-005 — Safe resume:** Resume requires an explicit recovery decision, remaining retry budget, and a safe action class. External side effects and destructive operations MUST NOT be automatically replayed.
- **REQ-TASK-006 — Cancellation:** Persist cancellation requests. Pending tasks may be cancelled immediately; running executors receive a cancellation token and MUST check it at safe interruption points, then stop safely.
- **REQ-TASK-007 — Verification:** Test migration from existing databases, persistence across restart, invalid transitions, concurrent transition races, idempotency conflicts, crash recovery, cancellation, retry exhaustion, and unsafe-replay denial.
- **REQ-TASK-008 — Orchestrator integration:** HeadAgent execution MUST create and transition durable task records and expose run status/recovery. A task-store primitive alone does not satisfy this requirement.


- **REQ-TASK-009 — Reproducible task recovery:** Persist the validated task input context required by an executor. Explicit resume after restart MUST restore the original goal, capability, action class, context and dependency references; missing or unsuccessful dependencies MUST block resumption.


## 19. Distributed task execution and worker safety (P0)

- **REQ-WORKER-001 — Atomic ownership:** Every worker claim MUST be atomic and uniquely owned; duplicate concurrent claims are forbidden.
- **REQ-WORKER-002 — Leases and heartbeats:** Running tasks MUST have expiring leases, owner identity, heartbeat timestamps and bounded lease renewal.
- **REQ-WORKER-003 — Fencing:** Every ownership grant MUST issue a monotonically increasing fencing token. Completion and every protected side-effect sink MUST reject stale tokens.
- **REQ-WORKER-004 — Safe lease recovery:** Expired leases MUST be reaped. Automatic requeue is limited to explicitly idempotent, read-only actions; uncertain side effects require reconciliation.
- **REQ-WORKER-005 — Bounded retry policy:** Retry only classified transient failures, respect deadlines and retry budgets, use exponential backoff with jitter, and avoid retry multiplication across layers.
- **REQ-WORKER-006 — DAG-aware queueing:** A task MUST NOT be claimed until all declared dependencies have succeeded. Failed dependencies MUST be durably blocked.
- **REQ-WORKER-007 — Persistent worker lifecycle:** Workers MUST support graceful shutdown, lease renewal, observable status, and restart without losing the durable task ledger.
- **REQ-WORKER-008 — Deployment guarantees:** Single-host SQLite coordination MUST NOT be described as multi-host distributed execution. Multi-host mode requires a transactional server database or durable workflow service, fencing-aware sinks, fault-injection tests and operational acceptance.


## 20. Semantic evidence assessment (P0)

- **REQ-SEMANTIC-001 — Exact-span assessment:** Semantic evaluators MUST receive exact immutable evidence-version quote spans and stable citation IDs, not ungrounded summaries alone.
- **REQ-SEMANTIC-002 — Provenance diversity:** Report source-host diversity separately from actual publisher/research-group independence; hostname count MUST NOT be represented as proof of independence.
- **REQ-SEMANTIC-003 — Constrained verdicts:** A semantic judge MUST return a bounded verdict and only reference supplied evidence-link IDs. Unknown IDs, malformed outputs and untrusted quote instructions MUST fail closed.
- **REQ-SEMANTIC-004 — Human review boundary:** A model-generated entailment/support verdict MUST NOT by itself mark a scientific claim VERIFIED or REJECTED. Persist it as NEEDS_REVIEW until independent review and contradiction checks are complete.
- **REQ-SEMANTIC-005 — Uncertainty and conflict:** Insufficient evidence, contradictory citations, low source diversity and unsupported claims MUST remain explicit; no synthetic confidence score may substitute for evidence.


## 21. Governed self-repair and release acceptance (P0)

- **REQ-REPAIR-001 — Reproducible checkpoint:** Every repair candidate MUST create a verified checkpoint and file manifest before validation or promotion.
- **REQ-REPAIR-002 — Isolated validation:** Generated changes MUST be tested in a digest-pinned, resource-limited, network-restricted sandbox. Host execution fallback is forbidden.
- **REQ-REPAIR-003 — Explicit approval:** Promotion MUST require explicit approval after validation; model confidence or test success alone is not approval.
- **REQ-REPAIR-004 — Rollback contract:** Promotion failure MUST invoke a defined rollback/reconciliation path or report rollback unavailable/failed. Never claim rollback success without callback success.
- **REQ-REPAIR-005 — No autonomous protected writes:** URI MUST NOT auto-merge, push to protected branches, or deploy production from generated code without explicit operator authorization.
- **REQ-REPAIR-006 — Production acceptance:** Release eligibility MUST require health, backup/restore, database integrity, worker fencing, configured model route, live model probe, sandbox probe and target-environment checks. Skipped checks MUST prevent release eligibility.


## 22. Multi-host PostgreSQL execution backend (P0)

- **REQ-DIST-001 — Shared coordination authority:** Multi-host workers MUST use a server-side transactional coordination store; local SQLite is single-host only.
- **REQ-DIST-002 — Atomic claim:** Competing workers MUST use row-level lock/skip-locked semantics or an equivalent atomic claim protocol.
- **REQ-DIST-003 — Fencing and lease safety:** Each claim MUST issue a monotonic fencing token; heartbeat and terminal writes MUST validate current owner/token/expiry.
- **REQ-DIST-004 — DAG-aware dispatch:** A task MUST NOT be claimed until all declared dependencies succeeded; terminal dependency failure MUST block descendants.
- **REQ-DIST-005 — Replay safety:** Automatic retry/reclaim MUST be limited to idempotent read-only actions and classified transient failures until external side-effect reconciliation exists.
- **REQ-DIST-006 — Multi-host integration:** PostgreSQL concurrency, lock contention, expiry, fencing, retry and restart behavior MUST be exercised against a real PostgreSQL service in CI.


## 23. Multi-provider model execution (P0)

- **REQ-MODEL-001 — Provider abstraction:** Planner and specialist-creator requests MUST use a provider-neutral structured completion interface.
- **REQ-MODEL-002 — Explicit route policy:** Provider/model selection MUST honor capability, data-class allowlists, priority and operator configuration.
- **REQ-MODEL-003 — Conservative failover:** Only classified transient provider failures may trigger fallback. Safety refusals, malformed outputs and business/schema errors MUST NOT be routed around.
- **REQ-MODEL-004 — Circuit breaking:** Repeated transient failures MUST open a bounded circuit; successful calls reset route health.
- **REQ-MODEL-005 — Secret handling:** Provider keys MUST come from explicit secret/environment injection, never source files, logs or model-generated config.
- **REQ-MODEL-006 — Provider acceptance:** Each configured provider requires live contract tests, quota/error behavior, structured-output conformance and privacy/data-residency review before production use.


## 24. Run-level DAG recovery (P0)

- **REQ-DAG-RECOVERY-001 — Durable run summary:** A run summary MUST derive from persisted task states and must never infer success from an empty, partial or missing task set.
- **REQ-DAG-RECOVERY-002 — Run-scoped recovery:** Operators MUST be able to recover/reconcile one run without mutating unrelated runs.
- **REQ-DAG-RECOVERY-003 — Dependency release:** Recovered child tasks MUST remain pending until every dependency succeeds.
- **REQ-DAG-RECOVERY-004 — Unsafe quarantine:** Expired or exhausted non-idempotent tasks MUST remain interrupted for explicit reconciliation; descendants MUST be blocked.
- **REQ-DAG-RECOVERY-005 — Recovery evidence:** Reaping, retries, blocking and terminal outcomes MUST be observable in durable event/status records.
