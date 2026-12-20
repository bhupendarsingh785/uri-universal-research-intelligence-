from __future__ import annotations

import pytest

from uri_core.agent_store import SQLiteAgentStore


def create(store, **overrides):
    values = {
        "run_id": "run-001",
        "goal": "Research quantum error correction",
        "capability": "quantum_research",
        "action_class": "research",
        "dependencies": ("task-0",),
        "idempotency_key": "request-001",
        "max_attempts": 2,
    }
    values.update(overrides)
    return store.create_task_run(**values)


def test_task_run_is_durable_and_idempotent(tmp_path):
    path = tmp_path / "tasks.sqlite"
    store = SQLiteAgentStore(path)
    first = create(store)
    same = create(SQLiteAgentStore(path))
    assert same["task_run_id"] == first["task_run_id"]
    assert same["state"] == "pending"
    assert same["dependencies"] == ("task-0",)
    assert same["attempt_count"] == 0


def test_idempotency_key_cannot_alias_different_task(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    create(store)
    with pytest.raises(ValueError, match="different task"):
        create(store, goal="Different goal")


def test_task_run_state_machine_and_retry_limit(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    task = create(store)
    running = store.transition_task_run(
        task["task_run_id"], state="running", expected_state="pending"
    )
    assert running["attempt_count"] == 1
    succeeded = store.transition_task_run(
        task["task_run_id"], state="succeeded", expected_state="running",
        output={"evidence_count": 4},
    )
    assert succeeded["output"] == {"evidence_count": 4}
    with pytest.raises(ValueError, match="invalid"):
        store.transition_task_run(
            task["task_run_id"], state="running", expected_state="succeeded"
        )
    with pytest.raises(RuntimeError, match="concurrently"):
        store.transition_task_run(
            task["task_run_id"], state="failed", expected_state="running"
        )


def test_crash_recovery_marks_running_tasks_interrupted_without_replay(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    task = create(store, idempotency_key=None)
    store.transition_task_run(task["task_run_id"], state="running", expected_state="pending")
    assert store.recover_interrupted_task_runs() == 1
    interrupted = store.get_task_run(task["task_run_id"])
    assert interrupted["state"] == "interrupted"
    assert interrupted["attempt_count"] == 1
    resumed = store.resume_task_run(task["task_run_id"])
    assert resumed["state"] == "pending"
    assert resumed["attempt_count"] == 1


def test_external_side_effects_cannot_be_resumed_automatically(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    task = create(store, action_class="external_side_effect", idempotency_key=None)
    store.transition_task_run(task["task_run_id"], state="running", expected_state="pending")
    store.recover_interrupted_task_runs()
    with pytest.raises(PermissionError, match="cannot be automatically resumed"):
        store.resume_task_run(task["task_run_id"])


def test_task_cancellation_and_pending_cancellation(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    pending = create(store, idempotency_key=None)
    cancelled = store.request_task_cancellation(pending["task_run_id"])
    assert cancelled["state"] == "cancelled"
    assert cancelled["cancellation_requested"] is True
    running = create(store, idempotency_key=None, run_id="run-002")
    store.transition_task_run(running["task_run_id"], state="running", expected_state="pending")
    requested = store.request_task_cancellation(running["task_run_id"])
    assert requested["state"] == "running"
    assert requested["cancellation_requested"] is True


def test_task_run_rejects_invalid_bounds_and_non_json_outputs(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    with pytest.raises(ValueError, match="max_attempts"):
        create(store, max_attempts=0, idempotency_key=None)
    task = create(store, idempotency_key=None)
    store.transition_task_run(task["task_run_id"], state="running", expected_state="pending")
    with pytest.raises(ValueError, match="finite JSON"):
        store.transition_task_run(
            task["task_run_id"], state="succeeded", expected_state="running",
            output={"not_finite": float("nan")},
        )


def test_task_run_listing_filters_by_run_and_state(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    first = create(store, idempotency_key=None)
    second = create(store, idempotency_key=None, run_id="run-002")
    store.transition_task_run(first["task_run_id"], state="running", expected_state="pending")
    assert len(store.list_task_runs(run_id="run-001", state="running")) == 1
    assert len(store.list_task_runs(run_id="run-002", state="pending")) == 1


def test_idempotency_key_cannot_change_retry_budget(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    create(store)
    with pytest.raises(ValueError, match="different task"):
        create(store, max_attempts=3)


def test_system_modification_tasks_cannot_be_resumed_automatically(tmp_path):
    store = SQLiteAgentStore(tmp_path / "tasks.sqlite")
    task = create(store, action_class="modify_system", idempotency_key=None)
    store.transition_task_run(task["task_run_id"], state="running", expected_state="pending")
    store.recover_interrupted_task_runs()
    with pytest.raises(PermissionError, match="system-modifying"):
        store.resume_task_run(task["task_run_id"])


def test_task_context_is_persisted_and_part_of_idempotent_identity(tmp_path):
    store = SQLiteAgentStore(tmp_path / "task-context.sqlite")
    task = create(store, context=(("tool", "research.execute_dsl"), ("mode", "strict")))
    reopened = SQLiteAgentStore(tmp_path / "task-context.sqlite")
    assert reopened.get_task_run(task["task_run_id"])["context"] == (
        ("tool", "research.execute_dsl"), ("mode", "strict")
    )
    with pytest.raises(ValueError, match="different task"):
        create(reopened, context=(("tool", "other"), ("mode", "strict")))
