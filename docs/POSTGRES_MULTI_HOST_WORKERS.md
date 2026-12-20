# PostgreSQL multi-host worker queue

PostgresWorkerQueue is the multi-host coordination backend. It uses PostgreSQL transactions and row-level locking with SKIP LOCKED, lease owner/expiry, heartbeat and monotonically increasing fencing tokens. Claims, heartbeat and completion are database-atomic. DAG dependencies are checked before claim; terminal failed parents are reconciled into blocked descendants. Only READ/RESEARCH actions are automatically claimable/retryable. Retries are bounded and limited to transient error classes. Worker lifecycle is compatible with the persistent polling worker.

Install with `pip install -e ".[postgres,dev]"`, configure a PostgreSQL DSN, call `migrate()` once under deployment migration control, then start multiple PersistentWorker processes against the same database. PostgreSQL is the coordination authority across hosts. Use TLS, least-privilege database roles, backups, monitoring and connection pooling in production.

The CI integration suite runs against a disposable PostgreSQL service and verifies SKIP LOCKED exclusivity, fencing, heartbeat, DAG dependencies, idempotency and unsafe-action exclusion. This does not certify production topology, managed database failover, network partitions, throughput limits or fencing at external side-effect sinks. External effects remain excluded from automatic replay.


## DAG run recovery

- `recover_run(run_id)` reaps expired leases for that run, safely requeues only idempotent READ/RESEARCH work within the attempt budget, reconciles terminal failed dependencies into blocked descendants, and returns a run-level summary.
- `summarize_run(run_id)` reports pending/running/succeeded/failed/blocked/cancelled/interrupted counts. A run is only succeeded when every task succeeded.
- Expired external-side-effect, destructive, system-modification, or exhausted tasks remain interrupted for explicit operator reconciliation; descendants are blocked.
- This recovery is task-ledger/DAG dependency recovery. It does not replay unknown external effects or reconstruct missing task definitions that were never persisted.
