# URI Language & Technology Creation Workbench — Engineering Specification

**Status:** Target specification; not implemented or verified by this document.
**Requirement family:** REQ-LANG-001 through REQ-LANG-014; extends REQ-RESEARCH-CREATE-005/006.
**Design rule:** Research first, generate only against an approved specification, execute only in an isolated sandbox, and declare completion only with reproducible evidence.

## 1. Mission and boundary

The Workbench enables URI to research, design, implement, test, document, package, and maintain original programming languages, domain-specific languages (DSLs), compilers, interpreters, runtimes, developer tools, algorithms, protocols, and other technical artifacts. It must distinguish:
- learning or explaining an existing language;
- creating a syntax/grammar proposal;
- implementing a parser or interpreter prototype;
- delivering a usable language toolchain;
- demonstrating a genuinely novel contribution.

A generated name, syntax, or code sample is not proof of a new programming language or a novel invention. Novelty claims require prior-art research and explicit limitations. No universal “create anything” claim is allowed.

## 2. Language workbench pipeline

1. Goal intake: intended users, problem, target domains, platforms, performance, safety, interoperability, licensing, budget and constraints.
2. Research dossier: primary specifications, existing languages/DSLs, academic literature, patents where appropriate, compiler/runtime precedents, security advisories, license/terms and known limitations.
3. Comparative design: identify alternatives, trade-offs, prior art, unmet needs and measurable design goals.
4. Language specification: lexical grammar, syntax grammar, precedence/associativity, names/scopes, types, mutability, evaluation order, memory/ownership model, concurrency, errors/exceptions, modules/imports, FFI, standard library, versioning and compatibility.
5. Formal semantics: operational or denotational semantics as appropriate; invariants and undefined/implementation-defined behavior explicitly stated.
6. Frontend: source mapping, lexer, parser, AST, diagnostics, semantic analysis, symbol resolution and type checker.
7. IR: typed, versioned intermediate representation with verifier, serialization rules and stable transformation contracts.
8. Backend: interpreter/VM, bytecode, WebAssembly, LLVM or MLIR lowering, or a documented custom backend selected by evidence and target requirements.
9. Runtime/tooling: memory management, scheduler/concurrency model, standard library, package/dependency manager, formatter, linter, LSP/editor integration, debugger, profiler and build tool as scope requires.
10. Validation: positive/negative tests, golden tests, parser fuzzing, property-based tests, differential tests, metamorphic tests, compiler validation, sanitizers, benchmarks and reproducible builds.
11. Security: capability boundaries, memory safety strategy, unsafe/FFI boundary, dependency integrity, supply-chain controls, sandboxed compilation/execution, resource quotas and secret isolation.
12. Release: versioned spec, source, binaries/packages, SBOM, licenses/notices, docs/tutorials, migration guide, compatibility matrix, test report, benchmark report and rollback plan.
13. Maintenance: issue triage, regression corpus, semantic versioning, deprecation policy, reproducible release and security response.

## 3. Compiler architecture choices

Do not mandate one compiler framework for every language. Choose per project:
- A small interpreter/bytecode VM for rapid experimental DSLs and safe initial semantics.
- LLVM when native code generation, optimization and mature CPU targets justify its integration and build cost.
- MLIR when the language has multiple abstraction levels, tensor/dataflow operations, domain-specific transformations or specialized hardware lowering.
- WebAssembly when portable sandboxed deployment is a target; still apply capability/resource controls and do not treat a WASM boundary as a complete security proof.
- Existing parser generators or language toolchains where they reduce risk; record versions, licenses and trade-offs.

Keep frontend semantics independent from backend-specific implementation. Require verifier passes at IR boundaries and preserve source locations through transformations.

## 4. Required language categories and creation modes

The workbench should support a growing, explicitly tested catalogue rather than claiming every category is already supported:
- General-purpose systems and application languages.
- Scripting, automation and embedded extension languages.
- Domain-specific languages for AI/ML, data engineering, scientific computing, physics, chemistry, biology, robotics, simulation, graphics and finance.
- Hardware description and verification languages, including HDL/RTL-oriented flows.
- Query, schema, configuration, workflow and policy languages.
- Parallel, distributed, GPU and accelerator programming models.
- Safe educational and visual/block-based languages.
- Interoperability layers, transpilers, bindings and source-to-source tools.

Creation modes: new language; DSL embedded in an existing host; transpiler; compiler frontend/backend; interpreter/VM; language extension; formatter/linter/analyzer; package/runtime tooling. Each mode has a separate acceptance contract.

## 5. Required test and rejection loop

The system must actively try to disprove its own output. It must not merely generate code and test only the happy path.

- Specification review: ambiguity, contradictory rules, undefined behavior, missing examples and inconsistent grammar.
- Parser tests: valid programs, invalid tokens, malformed nesting, precedence, Unicode, comments, large/deep inputs and recovery behavior.
- Semantic tests: undeclared names, type mismatches, invalid control flow, lifetime/ownership violations, module cycles and FFI misuse.
- Runtime tests: arithmetic boundaries, overflow, memory, concurrency, exceptions, cancellation, resource exhaustion and deterministic behavior.
- Compiler correctness: interpreter-vs-compiled differential tests; reference implementation comparisons; IR verifier; optimization-preservation tests.
- Fuzzing: grammar-aware and mutation fuzzing with time/memory ceilings; minimize and retain every crash or semantic mismatch.
- Property/metamorphic tests: invariants and transformations that must preserve results.
- Security tests: sandbox escape attempts, path traversal, symlink attacks, malicious dependencies/build scripts, network access, secret exfiltration and denial-of-service inputs.
- Performance: compile time, startup, throughput, memory, binary size and workload-specific comparisons against relevant baselines.
- Reproducibility: pinned toolchain/dependencies, lockfiles, build provenance, deterministic inputs and retained artifacts.

Failure workflow: reproduce → classify severity → isolate root cause → patch → add permanent regression test → rerun focused suite → rerun full supported matrix → run security/performance checks affected by the change → publish evidence. Failed generated candidates are rejected or quarantined; they are never silently promoted.

## 6. Autonomous research and improvement governance

Agents may propose design changes, generate patches, run tests in disposable workspaces, compare alternatives and prepare pull requests. They may not silently rewrite protected branches, remove tests, weaken acceptance criteria, publish packages, deploy, alter credentials, or delete user data. Require explicit approval for destructive, external, financial, release and deployment actions. Every run records goal, plan/spec revision, model/provider/version, prompts or reproducible generation inputs where safe, sources, dependencies, commands, environment, artifacts, test results, costs and approvals.

“Self-improvement” means evidence-backed proposal and validated patch cycles—not uncontrolled self-modification, not changing the governing safety policy, and not claiming the model itself has been trained. Training/fine-tuning remains a separate gated program.

## 7. Requirement IDs and acceptance gates

- REQ-LANG-001: Research existing languages, compiler architectures, standards and prior art with provenance and source-policy checks.
- REQ-LANG-002: Produce a versioned language/DSL design specification with explicit semantics and examples.
- REQ-LANG-003: Generate a grammar and lexer/parser with source spans and actionable diagnostics.
- REQ-LANG-004: Implement semantic analysis, symbol resolution and type checking appropriate to the language.
- REQ-LANG-005: Define a typed, versioned IR and verifier, or document why the selected interpreter architecture does not require a separate IR.
- REQ-LANG-006: Provide at least one executable implementation path (interpreter/VM/compiler/transpiler) with reproducible execution.
- REQ-LANG-007: Provide runtime and standard-library contracts, including memory, errors, concurrency and FFI boundaries where applicable.
- REQ-LANG-008: Provide formatter, test runner, package/dependency handling and developer diagnostics appropriate to the declared release level.
- REQ-LANG-009: Use negative, boundary, fuzz, property, differential and regression tests appropriate to semantics and risk.
- REQ-LANG-010: Verify sandbox, filesystem, process, network, resource and secret isolation for generated code and build scripts.
- REQ-LANG-011: Measure correctness, performance, memory, compile time and compatibility against declared baselines.
- REQ-LANG-012: Publish docs, tutorials, examples, license notices, SBOM, versioning and migration/compatibility notes.
- REQ-LANG-013: Maintain a defect corpus and reject/quarantine candidates until fixes and regression evidence pass.
- REQ-LANG-014: Preserve human approval and audit for branch writes, package releases, deployment, destructive changes and external actions.

Minimum first vertical slice: a small original DSL with a written grammar/spec, lexer/parser, AST, semantic validation, interpreter or bytecode VM, standard operations, diagnostics, positive/negative tests, fuzz/property tests, deterministic sample programs, documentation and exact CI evidence. Do not start by attempting a full general-purpose language or native compiler before this vertical slice passes.

## 8. Release levels

- L0 Research proposal: sourced design only; no execution claim.
- L1 Parser prototype: grammar/parser and examples; no runtime completeness claim.
- L2 Executable prototype: interpreter/VM and tests; not production-ready.
- L3 Developer preview: versioned semantics, tooling, docs, broad tests, sandbox and reproducible packages.
- L4 Stable release: compatibility policy, security review, supported targets, operational support, performance baselines and release artifacts.

Every generated language must show its release level prominently. “Complete” is not a release level.

## 9. External primary references

- LLVM language frontend tutorial: https://llvm.org/docs/tutorial/MyFirstLanguageFrontend/index.html
- LLVM IR language reference: https://llvm.org/docs/LangRef.html
- MLIR language reference: https://mlir.llvm.org/docs/LangRef/
- MLIR documentation, dialects, pass infrastructure, verification and testing: https://mlir.llvm.org/docs/
- LLVM 2026 developer meeting: https://llvm.org/devmtg/2026-04/
- WebAssembly specifications: https://webassembly.org/specs/
- OWASP ASVS: https://owasp.org/www-project-application-security-verification-standard/
- OWASP Cheat Sheet Series: https://cheatsheetseries.owasp.org/

The selected toolchain's current official docs, license and supported version must be rechecked when implementation begins. The references above are design inputs, not endorsements or a declaration of dependency selection.


## 8. Implemented first vertical slice — URI Research Plan DSL v0.1

**Implementation:** `src/uri_core/language_dsl.py`  
**Status:** Executable declarative DSL slice; not a general-purpose programming language or compiler.

The first DSL accepts a research goal, worker count, multiple topics, sub-questions and HTTPS candidate source URLs, then compiles the source into a validated `ResearchPlan`. It includes a lexer, JSON-string handling, comments, source-positioned syntax errors, source/token/topic bounds, URL validation through the existing research-plan contracts, and negative tests. The compiler itself performs no network access and never evaluates embedded code. The optional `execute_research_plan_dsl(source, runner)` entry point executes the compiled plan only through an injected `ResearchPlanRunner`, whose fetcher must enforce source policy, host allow-lists, quotas and network safety.

Example:

```text
plan "Quantum foundations review" {
  workers 4;
  topic "Quantum entanglement" {
    ask "How is entanglement experimentally verified?";
    ask "What are the main loopholes in Bell tests?";
    source "https://arxiv.org";
    source "https://api.crossref.org";
  }
}
```

This demonstrates a working DSL-to-domain-object path and an end-to-end DSL-to-policy-aware-research-runner path. It does not yet provide user-defined grammar generation, general-purpose types/functions/modules, an intermediate representation, bytecode/native compiler, package manager, formatter, language server, debugger, fuzzing campaign or cross-backend differential testing. REQ-LANG-001..014 remain in progress except for the limited parser/validation/plan-compilation acceptance slice evidenced by the tests.
