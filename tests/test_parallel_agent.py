from __future__ import annotations

from threading import Event, Lock, Thread
from time import sleep

import pytest

from uri_core.agents import AgentFactory, AgentRegistry, AgentSpec, AgentTask, HeadAgent
from uri_core.agent_store import SQLiteAgentStore
from uri_core.parallel import ParallelHeadAgent


def build_head(planner, executor, path=None, *, max_concurrent=2):
    store = SQLiteAgentStore(path) if path else None
    registry = AgentRegistry(store)
    factory = AgentFactory(registry, lambda spec: executor)
    head = HeadAgent(registry=registry, factory=factory, planner=planner)
    head.create_specialist(AgentSpec(
        "Parallel Worker", "Executes independent work", ("work",),
        max_concurrent_tasks=max_concurrent,
    ))
    return store, head


def test_independent_tasks_run_concurrently_and_are_persisted(tmp_path):
    gate = Event()
    lock = Lock()
    active = 0
    peak = 0

    def executor(task):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        gate.wait(timeout=2)
        with lock:
            active -= 1
        return task.task_id

    planner = lambda goal: [
        AgentTask("one", "work", task_id="one"),
        AgentTask("two", "work", task_id="two"),
    ]
    store, head = build_head(planner, executor, tmp_path / "parallel.sqlite")
    release = Thread(target=lambda: (sleep(0.1), gate.set()))
    release.start()
    results = ParallelHeadAgent(head, max_workers=2).execute("parallel")
    release.join()
    assert peak == 2
    assert {result.output for result in results} == {"one", "two"}
    assert all(result.success for result in results)
    assert {row["state"] for row in store.list_task_runs()} == {"succeeded"}


def test_dependency_waits_for_success_and_failed_parent_blocks_child():
    calls = []

    def executor(task):
        calls.append(task.task_id)
        if task.task_id == "parent":
            raise RuntimeError("broken")
        return task.task_id

    planner = lambda goal: [
        AgentTask("child", "work", task_id="child", depends_on=("parent",)),
        AgentTask("parent", "work", task_id="parent"),
    ]
    _, head = build_head(planner, executor)
    results = ParallelHeadAgent(head, max_workers=2).execute("dependency")
    by_goal = {result.task_goal: result for result in results}
    assert calls == ["parent"]
    assert not by_goal["parent"].success
    assert not by_goal["child"].success
    assert "dependency failed" in by_goal["child"].error


def test_parallel_scheduler_honors_per_agent_concurrency_limit():
    gate = Event()
    lock = Lock()
    active = 0
    peak = 0

    def executor(task):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        gate.wait(timeout=2)
        with lock:
            active -= 1
        return task.task_id

    planner = lambda goal: [AgentTask(str(i), "work", task_id=str(i)) for i in range(4)]
    _, head = build_head(planner, executor, max_concurrent=1)
    release = Thread(target=lambda: (sleep(0.1), gate.set()))
    release.start()
    results = ParallelHeadAgent(head, max_workers=4).execute("limit")
    release.join()
    assert all(item.success for item in results)
    assert peak == 1


def test_parallel_scheduler_rejects_invalid_worker_bounds():
    _, head = build_head(lambda goal: [], lambda task: None)
    with pytest.raises(ValueError):
        ParallelHeadAgent(head, max_workers=0)
