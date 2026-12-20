from __future__ import annotations

import pytest

from uri_core.agent_store import SQLiteAgentStore
from uri_core.run_status import summarize_task_run


def create(store, run_id, task_id):
    return store.create_task_run(
        run_id=run_id, task_id=task_id, goal=f"goal {task_id}",
        capability="research", action_class="research", max_attempts=2,
    )


def test_run_summary_reports_complete_success(tmp_path):
    store = SQLiteAgentStore(tmp_path / "summary.sqlite")
    first = create(store, "run-a", "a")
    second = create(store, "run-a", "b")
    for item in (first, second):
        store.transition_task_run(item["task_run_id"], state="running", expected_state="pending")
        store.transition_task_run(item["task_run_id"], state="succeeded", expected_state="running",
                                   output={"ok": True})
    summary = summarize_task_run(store, "run-a")
    assert summary.state == "succeeded"
    assert summary.total_tasks == 2
    assert dict(summary.state_counts)["succeeded"] == 2
    assert summary.as_dict()["task_runs"][0]["state"] == "succeeded"


def test_run_summary_distinguishes_interrupted_from_failed(tmp_path):
    store = SQLiteAgentStore(tmp_path / "summary.sqlite")
    first = create(store, "run-b", "a")
    second = create(store, "run-b", "b")
    store.transition_task_run(first["task_run_id"], state="running", expected_state="pending")
    store.recover_interrupted_task_runs()
    store.transition_task_run(second["task_run_id"], state="failed", expected_state="pending",
                               error="failed before dispatch")
    summary = summarize_task_run(store, "run-b")
    assert summary.state == "interrupted"
    assert dict(summary.state_counts)["interrupted"] == 1
    assert dict(summary.state_counts)["failed"] == 1


def test_run_summary_rejects_unknown_run_and_invalid_arguments(tmp_path):
    store = SQLiteAgentStore(tmp_path / "summary.sqlite")
    with pytest.raises(KeyError, match="unknown task run"):
        summarize_task_run(store, "missing")
    with pytest.raises(ValueError):
        summarize_task_run(store, "")
