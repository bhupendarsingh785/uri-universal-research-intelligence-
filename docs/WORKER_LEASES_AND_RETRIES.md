# URI worker leases, fencing, retries and persistent polling

## Implemented: single-host shared SQLite worker mode

- Atomic task claiming serializes writers with BEGIN IMMEDIATE.
- Claims only pending, non-cancelled READ/RESEARCH tasks whose DAG dependencies have succeeded.
- Every claim increments a persistent fencing token and stores worker identity, heartbeat and expiry.
- Heartbeat and completion require the current owner, token, running state and unexpired lease.
- Stale workers cannot commit a result after lease expiry/reclaim.
- Lease reaping requeues only READ/RESEARCH tasks within the attempt budget. Other action classes become interrupted for explicit reconciliation.
- Retry policy is bounded, exponential-backoff with optional jitter, and limited to transient error classes on READ/RESEARCH actions.
- PersistentWorker supports run_once and run_forever polling and renews its lease while the handler runs.

## Deployment boundary

This is multi-process coordination on one host with a file-backed SQLite database and reliable local filesystem locking. It is not multi-host distributed coordination and is not certified for network filesystems or high-throughput production. Multi-host deployment requires a transactional server database (for example PostgreSQL row locking/skip-locked claims), durable broker/worker operations and integration/fault-injection tests. Fencing only protects a downstream side-effect sink if that sink validates the fencing token; the task ledger cannot undo an external side effect already performed by a stale process.

Only READ/RESEARCH tasks are automatically claimable/replayable. Artifact creation, system modification, external side effects and destructive tasks require separate idempotency, reconciliation and approval contracts.

## Verification

Regression tests cover competing worker claims, lease expiry/reclaim, stale-token rejection, heartbeat, bounded retries, permanent failures, unsafe-action exclusion, DAG dependency ordering and persistent worker execution. Exact-head CI is required before this increment is declared verified.
