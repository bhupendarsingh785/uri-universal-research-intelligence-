"""Run-level aggregation for the durable URI task ledger."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .agent_store import SQLiteAgentStore


@dataclass(frozen=True, slots=True)
class TaskRunSummary:
    run_id: str
    state: str
    total_tasks: int
    state_counts: tuple[tuple[str, int], ...]
    task_runs: tuple[dict[str, Any], ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "state": self.state,
            "total_tasks": self.total_tasks,
            "state_counts": dict(self.state_counts),
            "task_runs": [dict(item) for item in self.task_runs],
        }


def summarize_task_run(store: SQLiteAgentStore, run_id: str) -> TaskRunSummary:
    """Return a deterministic aggregate; never infer success from partial task data."""
    if not isinstance(store, SQLiteAgentStore):
        raise TypeError("store must be an SQLiteAgentStore")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("run_id must be a non-empty string")
    tasks = store.list_task_runs(run_id=run_id.strip(), limit=1000)
    if not tasks:
        raise KeyError(f"unknown task run: {run_id}")
    states = ("pending", "running", "succeeded", "failed", "blocked", "cancelled", "interrupted")
    counts = {state: 0 for state in states}
    for task in tasks:
        counts[task["state"]] += 1
    if counts["running"]:
        state = "running"
    elif counts["pending"]:
        state = "pending"
    elif counts["interrupted"]:
        state = "interrupted"
    elif counts["failed"] or counts["blocked"]:
        state = "failed"
    elif counts["cancelled"]:
        state = "cancelled"
    elif counts["succeeded"] == len(tasks):
        state = "succeeded"
    else:
        state = "unknown"
    return TaskRunSummary(
        run_id=run_id.strip(),
        state=state,
        total_tasks=len(tasks),
        state_counts=tuple((key, counts[key]) for key in states),
        task_runs=tuple(tasks),
    )
