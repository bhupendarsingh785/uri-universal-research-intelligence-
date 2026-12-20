from __future__ import annotations

from uri_core.agent_store import SQLiteAgentStore
from uri_core.agents import (
    ActionClass, AgentFactory, AgentRegistry, AgentSpec, AgentTask, HeadAgent,
)


def build_head(path, planner):
    store = SQLiteAgentStore(path)
    registry = AgentRegistry(store)
    factory = AgentFactory(registry, lambda spec: lambda task: {"done": task.goal})
    head = HeadAgent(registry=registry, factory=factory, planner=planner)
    return store, registry, head


def test_head_agent_persists_successful_task_run(tmp_path):
    store, registry, head = build_head(
        tmp_path / "head.sqlite",
        lambda goal: [AgentTask(goal, "quantum", task_id="research-1")],
    )
    record = head.create_specialist(AgentSpec("Quantum", "Quantum specialist", ("quantum",)))
    result = head.execute("Compare quantum error correction")[0]
    persisted = store.get_task_run(result.task_run_id)
    assert result.success
    assert result.run_id == persisted["run_id"]
    assert persisted["task_id"] == "research-1"
    assert persisted["agent_id"] == record.agent_id
    assert persisted["state"] == "succeeded"
    assert persisted["attempt_count"] == 1
    assert persisted["output"] == {"done": "Compare quantum error correction"}


def test_head_agent_persists_failed_and_blocked_dependencies(tmp_path):
    store, registry, head = build_head(
        tmp_path / "dependency.sqlite",
        lambda goal: [
            AgentTask("first", "missing", task_id="first"),
            AgentTask("second", "never-run", task_id="second", depends_on=("first",)),
        ],
    )
    results = head.execute("Run dependent tasks")
    rows = {row["task_id"]: row for row in store.list_task_runs()}
    assert [item.success for item in results] == [False, False]
    assert rows["first"]["state"] == "failed"
    assert rows["second"]["state"] == "blocked"


def test_head_agent_persists_approval_denial_without_execution(tmp_path):
    store = SQLiteAgentStore(tmp_path / "approval.sqlite")
    registry = AgentRegistry(store)
    factory = AgentFactory(registry, lambda spec: lambda task: "should not run")
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [AgentTask(
            goal, "deploy", action_class=ActionClass.DESTRUCTIVE, task_id="deploy-1"
        )],
    )
    import pytest
    from uri_core.agents import ApprovalRequired
    with pytest.raises(ApprovalRequired):
        head.execute("Deploy release")
    row = store.list_task_runs()[0]
    assert row["state"] == "blocked"
    assert row["error"] == "explicit approval was not granted"
