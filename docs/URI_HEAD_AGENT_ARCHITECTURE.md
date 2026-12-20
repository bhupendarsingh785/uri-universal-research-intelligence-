# URI Head Agent and Agent Factory — Architecture V1

**Status:** Initial executable orchestration control-plane slice. Not a claim of a fully autonomous or human-level AI.
**Compatibility:** Additive. Existing research runtime and source-policy enforcement remain separate dependencies.

## Product requirement

URI has one logical **Head Agent** (Chief Intelligence Orchestrator) responsible for coordinating the whole system. It plans work, selects and creates specialists, delegates tasks, checks outputs, observes health, maintains an auditable record, and proposes safe system improvements. It is model-provider agnostic: reasoning models are replaceable adapters, while the control plane and policy remain deterministic.

There is no fixed domain allow-list. A specialist can declare a new capability string for any field or task. Capability breadth is not the same as unrestricted authority: research, analysis, learning, and artifact creation should be broadly available; production mutation, destructive operations, credential access, deployment, and external side effects require explicit policy and approval.

## Logical architecture

1. **Head Agent / Chief Orchestrator**
   - Goal understanding and decomposition via an injected planner/model adapter.
   - Selects agents by declared capability and availability.
   - Delegates, tracks outcomes, verifies results, and records audit events.
   - Maintains a system-level view through pluggable state, telemetry, and memory adapters.
2. **Agent Factory**
   - Builds agents from arbitrary domain-specific AgentSpec contracts.
   - Supports model, prompt, tools, skills, knowledge collections, and executor adapters.
   - New agent definitions are versioned and tested before promotion.
3. **Agent Registry**
   - Tracks identity, purpose, capability, version, tools, state and task outcomes.
   - Optional SQLite persistence stores versioned definitions, lifecycle counters and append-only task/audit events.
  - Restarted agents load disabled until executable adapters are explicitly rebound; executable code and credentials are never deserialized from the database.
4. **Specialist agents**
   - Research, science, engineering, software, testing, security, data, language creation, and future domains.
   - No assumption that every specialist already exists.
5. **Verification and quality**
   - Each task can be checked by a separate verifier.
   - Failed output is not silently accepted; failing agents are marked failed pending diagnosis/recovery.
6. **System maintenance**
   - Head Agent can inspect health and propose patches, tests, migrations, and rollback plans.
   - Generated code runs only in an isolated build/test sandbox.
   - Protected branch changes, destructive data operations, secret changes, releases and deployment remain approval-gated.

## Executable first slice

`uri_core.agents` currently provides:
- Immutable `AgentSpec` and `AgentTask` contracts.
- Thread-safe in-memory `AgentRegistry`.
- Extensible `AgentFactory` with injected executor builder.
- `HeadAgent` planner/delegation/verification flow with dependency-aware task ordering, missing-dependency/cycle rejection, and failed-dependency propagation.
- `StructuredPlanner` adapter contract that accepts provider-generated structured plans, validates every field locally, supports open-ended capability names, and rejects malformed/cyclic/oversized plans.
- Generic capability strings (no closed domain list).
- Approval gate for system mutation, destructive and external side-effect actions.
- Task outcome and audit records; failed agents transition to FAILED.

The planner and executor are injected interfaces. This slice does **not** include an LLM, durable memory, concurrent scheduling, tool sandbox, autonomous background loop, or automatic production self-modification. Those are subsequent implementation gates, not implied capabilities.

## Required next stages

- Extend the current SQLite schema migration lifecycle with backups, restore drills, and multi-process concurrency tests.
- Add concrete provider adapters/model routing, budgets, timeouts, cancellation and fallback. The provider-independent `StructuredPlanner` and `StructuredAgentCreator` contracts exist; a server-side OpenAI Responses adapter is included, but model ID and API key must be configured by deployment.
- Add bounded parallel scheduling, cancellation, durable run checkpoints, retries and idempotency; the initial dependency-aware sequential DAG execution is now implemented.
- Add scoped, expiring credentials and universal source-policy/network gateway integration for tool handlers.
- Add sandboxed code generation, static analysis, tests, fuzzing and reproducible builds.
- Add health telemetry, anomaly detection, incident state, backup/restore and recovery drills.
- Add memory retrieval with provenance, retention, correction and deletion.
- Add evaluation harness: planning success, task success, citation correctness, tool error rate, recovery rate, cost and latency.
- Add human approval workflow for protected system actions; record who approved what, when, and against which diff/checks.

## Safety as system reliability, not capability restriction

URI must not impose arbitrary topic or creation ceilings. It should support ambitious research and agent creation across domains. Guardrails are targeted at preserving integrity: isolation, least-privilege tool scopes, resource budgets, approval for irreversible/external actions, audit trails, backups, tests and rollback. A generated agent may explore and propose broadly, but must not be able to silently destroy data, leak secrets, bypass source rights, weaken tests, or mutate protected production state.

## Verification

The unit suite covers arbitrary capability names, factory creation, delegation, missing specialists, output verification, failure-state transitions, duplicate names, planner limits and approval gates. CI evidence is required before this slice is called verified.


## Durable registry implementation update

`SQLiteAgentStore` now persists agent identity/specification, arbitrary capability names, tool labels, version, concurrency declaration, lifecycle state, task counters and append-only task/audit events. It has a schema version table and refuses a database created by a newer schema version. The registry can reload definitions after restart; executors are intentionally absent after reload and must be rebound through `AgentFactory.restore`. This avoids persisting arbitrary executable objects or silently running stale code.

The store is a local single-node SQLite implementation. It is not yet a distributed multi-worker registry, encrypted multi-tenant memory service, or full backup/restore system. Those require separate deployment and operational verification.


## Agent security research incorporated

The tool boundary follows OWASP's agent security guidance: retrieved content and peer-agent output are untrusted; tool names are exact and pre-registered; agents receive per-agent allow-lists; input/output contracts are validated; high-impact tools require a separate approval callback; and invocations are audited. NIST's 2026 agent identity design discussion further motivates distinct agent identities, delegated authority attenuation, and short-lived/revocable authorization. URI's current code implements the exact tool allow-list and action approval boundary, but cryptographic agent identity, expiring credentials, signed delegation, and runtime revocation remain future gates.

Research references:
- OWASP AI Agent Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
- OWASP LLM03:2026 Excessive Agency: https://genai.owasp.org/llm2026/llm032026-excessive-agency/
- NIST Design Tenets for Agent Identity Management Systems: https://www.nist.gov/blogs/cybersecurity-insights/design-tenets-agent-identity-management-systems


The structured planner validates model output locally even if a provider claims schema-constrained generation. The planner adapter is not itself a language model and does not make URI intelligent without a configured model client.


## Versioned agent memory implementation update

SQLite schema migration v2 adds append-only agent memory revisions with owner-agent scope, namespace/key, JSON value, provenance source, trust label, optional expiry, and tombstones. Recall is scoped to the requesting agent plus global records; one agent cannot read another agent's private memory. Untrusted records are excluded by default and can be inspected explicitly. Updates append a revision rather than overwriting history; forgetting appends a tombstone. Memory values are bounded to 64 KiB and must be finite JSON. This is a local persistence primitive, not encrypted multi-user memory or a complete URI-wide knowledge graph.

The SQLite agent store also supports an atomic backup-to-file operation that runs `PRAGMA integrity_check` on the backup before publishing it, plus an integrity-check method. Automated scheduling, encryption-at-rest, off-site retention, restore drills and multi-node coordination remain deployment-level work.

The model-driven creator can produce an extensible `AgentSpec`, but its model adapter must be configured by the deployment. It does not let model output register executable handlers or add tools that are absent from the trusted catalogue.


## Disposable code sandbox implementation update

`DockerSandboxRunner` requires an image pinned by SHA-256 digest and refuses host execution fallback. It copies a bounded workspace, rejects symlinks, runs Docker with network disabled, read-only container root, dropped capabilities, non-root UID, no-new-privileges, bounded memory/CPU/PIDs/tmpfs and timeout, and captures stdout/stderr with strict byte caps. It returns a disposable workspace; promotion requires an explicit approval flag and a successful exit. The runner does not pull images at runtime. Deployments must pre-provision and review the pinned image, use rootless Docker or an equivalently hardened daemon, and perform adversarial container-escape testing. A Docker container is a defense-in-depth boundary, not a mathematical guarantee of isolation.


## System health and maintenance planning

`HealthMonitor` accepts named, side-effect-free probes from URI subsystems and returns a timestamped report with healthy/degraded/failed states. Probe exceptions are converted to bounded failure summaries without copying raw exception text into the report. `HeadAgent.inspect_health` records degraded/failed findings; `HeadAgent.maintain` invokes its planner only when a subsystem is not healthy. The resulting system-modification tasks still pass through the existing approval gate. Probes must be bounded and should not perform repair actions. Automatic scheduling, alert delivery, telemetry integrations and autonomous repair execution remain future work.


## OpenAI model adapter

`OpenAIResponsesClient` implements the provider-independent `complete(system_prompt, user_prompt, schema)` contract using the Responses API and strict JSON Schema output. It reads credentials only from a server-side environment variable (default `OPENAI_API_KEY`), requires an explicit model ID, sends `store=false`, applies request/response size and timeout limits, handles refusals/incomplete responses, rejects duplicate/non-finite JSON, and avoids logging provider response bodies or secrets. No API key is committed or supplied by this repository. OpenAI API usage is billed separately from ChatGPT; deployments must configure billing and budget controls.

Official references reviewed:
- Responses API create: https://developers.openai.com/api/reference/resources/responses/methods/create
- Structured Outputs: https://developers.openai.com/api/docs/guides/structured-outputs
- API authentication and key handling: https://developers.openai.com/api/reference/overview

`create_head_agent_runtime(...)` is the composition root: it wires the SQLite registry, model client, StructuredPlanner, StructuredAgentCreator, ToolRegistry and HealthMonitor without making a network call during startup. The deployment supplies its database path, model ID, API-key environment variable, trusted executor builder, and approval/verifier callbacks. Tools are registered by trusted application code after construction.

The agent store uses a dedicated `agent_schema_migrations` table rather than the evidence store's `schema_migrations` table. This allows the agent and evidence subsystems to share one SQLite database file without their independent migration version numbers colliding; a regression test opens both stores against the same file.
