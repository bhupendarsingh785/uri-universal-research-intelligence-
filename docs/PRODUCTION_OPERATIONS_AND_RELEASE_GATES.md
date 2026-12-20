# URI Production Operations and Release Gates

**Status:** Operational specification and acceptance checklist; not evidence of a deployed production environment.  
**Applies to:** URI only.  
**Release rule:** A gate is PASS only when its evidence is attached to the exact candidate commit and target environment.

## 1. Deployment topology decision

The current code supports a local SQLite mode and a PostgreSQL multi-host worker backend. Production must use a managed PostgreSQL service or a properly operated PostgreSQL cluster; SQLite is not the multi-host coordination database.

Before deployment, record:
- Hosting provider, region, network/VPC, compute sizing and service owner.
- PostgreSQL version, HA/failover model, TLS policy, connection pooler, storage limits and maintenance window.
- Runtime identity, least-privilege database role, secret manager and credential rotation owner.
- Object/artifact storage location, encryption, retention and restore operator.
- LLM provider/model allowlists, data classification, quotas, per-run budget and kill switch.
- Expected throughput, concurrency, queue depth, latency SLOs, availability target, RPO and RTO.

Do not deploy by guessing these values. Use a staging environment that mirrors the production topology before any production approval.

## 2. Required environment separation

Use isolated development, staging and production environments:
- Separate database instances/credentials and encryption keys.
- Separate model credentials and spend limits.
- No production data copied to development unless it is minimized and explicitly authorized.
- Production network egress denied by default; allow only documented provider endpoints.
- Build once, promote the same immutable artifact digest; do not rebuild between staging and production.

## 3. Database and worker operations

### PostgreSQL
- Require TLS with certificate verification; reject plaintext production DSNs.
- Use a dedicated non-superuser runtime role with only required schema/table permissions.
- Size connection pools against the database connection budget and worker replica count.
- Set statement, lock and idle-transaction timeouts; review query plans and indexes at expected queue volume.
- Enable encrypted automated backups and point-in-time recovery where supported.
- Alert on backup failure/age, storage headroom, connection saturation, replication lag, dead tuples and failover events.
- Perform a restore into an isolated database and verify application-level invariants before release.
- Document schema migration ordering and compatibility with rolling worker versions.

### Worker lifecycle
- Set explicit worker concurrency, lease duration, heartbeat interval, retry budget and graceful shutdown timeout.
- Ensure lease duration exceeds expected heartbeat jitter and work is checkpointed at safe boundaries.
- Fencing tokens must be checked at every state mutation. A downstream side-effect system must independently enforce idempotency/fencing; queue fencing alone cannot guarantee exactly-once external effects.
- Automatically replay only idempotent READ/RESEARCH work. Route uncertain, destructive and externally side-effecting work to operator review.
- Bound queue age, attempt count, payload size, execution time and provider spend.
- Provide a documented dead-letter/quarantine inspection and redrive process; redrive must preserve the original audit history and use a new authorized attempt.

## 4. Reliability and disaster-recovery drills

Before production:
1. Kill a worker during a safe read task; prove lease expiry, re-claim and single accepted completion.
2. Pause a worker beyond lease expiry; prove its stale fencing token cannot heartbeat or complete.
3. Interrupt PostgreSQL connectivity during claim, heartbeat and completion; verify bounded errors and safe recovery.
4. Restart the scheduler with pending, running, failed and dependency-blocked DAG nodes; verify run state and descendant propagation.
5. Trigger provider 429, 5xx, timeout, malformed JSON and safety refusal; verify only transient failures fall back and safety refusals never bypass policy.
6. Restore a backup into a clean environment; verify schema, task/event counts, evidence checksums and application startup.
7. Exercise failover and failback; record measured RTO/RPO and data loss, if any.
8. Test graceful SIGTERM/rolling restart with active leases and verify no unsafe replay.

Every drill needs timestamp, commit, environment, steps, expected/actual outcome, logs/metrics, owner and remediation ticket. A unit test is not a substitute for an infrastructure drill.

## 5. Security and supply-chain controls

- Run secret scanning against both the working tree and full Git history. Any confirmed exposed credential must be revoked/rotated; deleting it from the latest tree is insufficient.
- Run dependency vulnerability auditing and static security analysis on supported Python versions or a clearly justified dedicated security job.
- Generate an SBOM for each release artifact and retain it beside the artifact digest.
- Pin third-party GitHub Actions to reviewed immutable commit SHAs for a hardened production workflow; major-version tags are an interim maintenance convenience, not immutable supply-chain pinning.
- Use least-privilege workflow permissions; separate build, attest, deploy and approval jobs.
- Require protected-branch review, required checks and environment approval before production deployment.
- Scan container images and deployment manifests when those artifacts are introduced.
- Keep secrets out of source, logs, exception strings, test fixtures and build artifacts.
- Threat-model prompt injection, untrusted source content, SSRF, DNS rebinding, sandbox escape, dependency confusion, poisoned memory/evidence and cross-tenant access before exposing public interfaces.

## 6. Observability and SLOs

Instrument the service with OpenTelemetry-compatible traces, structured logs and metrics. Propagate a correlation/run/task ID across API, planner, model call, queue, worker, evidence store and external connector boundaries.

Minimum metrics:
- API request count, error rate and p50/p95/p99 latency.
- Research runs started/completed/failed; task states and oldest pending task age.
- Queue depth, lease expirations, stale-fence rejections, retries, quarantined tasks and worker heartbeats.
- Database pool saturation, query latency, connections, replication lag, storage and backup age.
- Provider requests, latency, 429/5xx/timeouts, fallback count, circuit-breaker state, tokens and spend by run/provider/model.
- Evidence ingestion counts by source/status, parser failures, checksum mismatches and review backlog.
- Sandbox execution duration, resource-limit terminations, denied promotions and rollback outcomes.

Logs must redact credentials, authorization headers, user secrets and sensitive research payloads. Use bounded-cardinality labels; do not put raw URLs, task IDs or user text in metric labels.

Define SLOs from the actual product journey before go-live. Alert on sustained error-budget burn and actionable conditions, not arbitrary single spikes. Every alert must link to an owner and runbook.

## 7. Model-provider governance

- Allowlist providers, model IDs, regions and data classes per route.
- Make data egress and retention terms explicit; block routes not approved for the payload's classification.
- Set per-user, per-run and global token/cost budgets, request deadlines and concurrency limits.
- Record model/provider/version, prompt-template version, schema version, latency, token usage, fallback reason and evaluation result without logging secrets.
- Keep safety refusal and policy denial terminal; do not route around them with fallback.
- Run live contract, latency, rate-limit and structured-output tests with operator credentials in a controlled budgeted environment.
- Evaluate quality on a versioned benchmark before changing route priority. Model inference is not model training; fine-tuning requires a separately approved dataset, rights review and evaluation plan.

## 8. Release pipeline and rollback

Required sequence:
1. Verify source commit and review approval.
2. Run tests, compile, lint/static checks, dependency audit, secret scan and PostgreSQL integration.
3. Build an immutable wheel/container and generate SBOM/provenance.
4. Deploy to staging using the exact artifact digest.
5. Run migrations with expand/contract compatibility and verify backup/restore.
6. Run smoke tests and workflow-level acceptance tests.
7. Obtain explicit production environment approval.
8. Deploy gradually; monitor SLOs, queue age, database health and provider spend.
9. Abort promotion on predefined thresholds.
10. Roll back application artifacts and configuration using a rehearsed procedure; use forward-fix for irreversible schema/data changes.

A successful rollback must include compatibility of persisted task payloads, evidence records and schema. Reverting application code alone is not sufficient.

## 9. Go/no-go checklist

A production release is NO-GO if any item is missing:
- [ ] Named owner, target hosting, region and approved architecture.
- [ ] TLS, IAM, secrets, network egress and least-privilege review.
- [ ] PostgreSQL HA, pool sizing, backup and successful restore evidence.
- [ ] Worker fencing, partition, stale-worker and restart drills.
- [ ] Downstream idempotency for every external side effect.
- [ ] Provider live contract tests, data-class policy and spend limits.
- [ ] Secret scan, dependency audit, SAST, SBOM and artifact provenance.
- [ ] Staging E2E, migration compatibility and rollback drill.
- [ ] Dashboards, SLOs, actionable alerts and incident runbooks.
- [ ] Explicit production approval and recorded release artifact digest.

## 10. Current limitations

The repository's PostgreSQL integration tests run against a disposable PostgreSQL 16 service in CI. They do not prove managed-database HA, TLS, network partitions, load capacity, backup retention, failover or restore time in the chosen hosting environment. The production acceptance harness intentionally rejects missing live model/sandbox probes. No production deployment is claimed until the above evidence exists.
