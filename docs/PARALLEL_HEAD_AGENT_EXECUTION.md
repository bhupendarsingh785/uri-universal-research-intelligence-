# Parallel Head Agent execution — engineering note

**Status:** implemented as an opt-in execution adapter; exact-head CI verification pending.  
**Scope:** bounded in-process threads, dependency-aware scheduling, durable per-task lifecycle.

## Contract

ParallelHeadAgent(head_agent, max_workers=4).execute(goal) runs the HeadAgent's existing planner and specialist registry without changing the existing sequential HeadAgent.execute contract.

- The planner output is validated and topologically checked using the existing HeadAgent dependency validator.
- Every durable task record is created before any task is submitted.
- Independent ready tasks are dispatched concurrently up to max_workers.
- A dependent task is eligible only after every dependency has succeeded; failed parents cause a durable blocked child.
- Each agent's AgentSpec.max_concurrent_tasks is enforced across concurrent assignments.
- Existing approval callbacks, cancellation tokens, output verification, audit events and attempt accounting are reused.
- Results are returned in deterministic planned/topological order, not completion order.
- Concurrency is opt-in. Existing sequential behavior remains unchanged.

## Boundaries and risks

This is an in-process thread scheduler, not a distributed scheduler. It does not provide process-independent worker leases, heartbeat renewal, fencing tokens, queue durability, or automatic restart of an entire DAG. After a process crash, existing task recovery semantics still apply: running tasks become interrupted and require explicit safe recovery. Executor implementations that opt into max_concurrent_tasks greater than one must be thread-safe. A process crash can leave external work in an unknown state; no external-side-effect task is replayed automatically.

## Verification plan

Regression tests cover actual overlap of independent work, per-agent concurrency limits, dependency failure propagation, durable terminal states, and invalid scheduler bounds. Python 3.11/3.12/3.13 CI must pass before this increment is treated as verified.
