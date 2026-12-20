# Durable run-level status API

summarize_task_run(store, run_id) aggregates the persisted task ledger into a deterministic TaskRunSummary containing the run ID, aggregate state, task count, per-state counts and ordered task records.

Aggregate-state precedence is intentionally conservative:
1. Any running task means running.
2. Otherwise any pending task means pending.
3. Otherwise any interrupted task means interrupted and requires recovery review.
4. Otherwise failed or blocked tasks mean failed.
5. Otherwise cancelled tasks mean cancelled.
6. Only an all-succeeded task set means succeeded.

Unknown run IDs raise KeyError; an empty or missing task set is never reported as success. The API is a read-only projection over the durable task ledger, not a scheduler or automatic recovery mechanism.
