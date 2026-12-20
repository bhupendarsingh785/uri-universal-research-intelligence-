from __future__ import annotations

import pytest

from uri_core.agents import (
    ActionClass, AgentFactory, AgentRegistry, AgentSpec, AgentState, AgentTask,
    ApprovalRequired, HeadAgent,
)


def make_head(*, approve=None, verifier=None):
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: {
        "agent": spec.name, "goal": task.goal
    })
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [AgentTask(goal, "quantum_simulation")],
        approval_callback=approve, verifier=verifier,
    )
    return head, registry


def test_factory_creates_specialist_for_arbitrary_domain_capability():
    head, registry = make_head()
    record = head.create_specialist(AgentSpec(
        "Quantum Lab", "Build and analyze quantum simulations",
        ("quantum_simulation", "numerical_methods"),
    ))
    result = head.execute("Compare two open-system solvers")
    assert result[0].success
    assert result[0].agent_id == record.agent_id
    assert registry.get(record.agent_id).completed_tasks == 1


def test_head_agent_does_not_restrict_new_capability_names():
    head, _ = make_head()
    head.create_specialist(AgentSpec("Bioinformatics", "Analyze omics", ("single_cell_atlas",)))
    head.planner = lambda goal: [AgentTask(goal, "single_cell_atlas")]
    assert head.execute("Analyze sample metadata")[0].success


def test_system_modification_requires_approval():
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: "changed")
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [AgentTask(goal, "maintenance", ActionClass.MODIFY_SYSTEM)],
    )
    head.create_specialist(AgentSpec("Maintainer", "Maintain URI", ("maintenance",)))
    with pytest.raises(ApprovalRequired):
        head.execute("Upgrade core")
    assert registry.snapshot()[0][2] == AgentState.READY.value


def test_approved_system_modification_runs():
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: "patch proposal")
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [AgentTask(goal, "maintenance", ActionClass.MODIFY_SYSTEM)],
        approval_callback=lambda task: True,
    )
    head.create_specialist(AgentSpec("Maintainer", "Maintain URI", ("maintenance",)))
    assert head.execute("Prepare safe upgrade")[0].success


def test_verification_failure_quarantines_agent_as_failed():
    head, registry = make_head(verifier=lambda task, output: False)
    record = head.create_specialist(AgentSpec("Researcher", "Research", ("quantum_simulation",)))
    result = head.execute("Find evidence")
    assert not result[0].success
    assert registry.get(record.agent_id).state is AgentState.FAILED
    assert registry.get(record.agent_id).failed_tasks == 1


def test_missing_specialist_is_reported_not_crashed():
    head, _ = make_head()
    result = head.execute("Do unavailable task")
    assert not result[0].success
    assert result[0].error == "no ready specialist"


def test_duplicate_names_and_invalid_specs_are_rejected():
    head, _ = make_head()
    head.create_specialist(AgentSpec("Researcher", "Research", ("research",)))
    with pytest.raises(ValueError):
        head.create_specialist(AgentSpec("researcher", "Duplicate", ("other",)))
    with pytest.raises(ValueError):
        AgentSpec("Empty", "No capabilities", ())


def test_planner_budget_and_output_contract_are_enforced():
    head, _ = make_head()
    head.max_tasks_per_run = 1
    head.planner = lambda goal: [
        AgentTask("one", "x"), AgentTask("two", "y")
    ]
    with pytest.raises(ValueError, match="max_tasks_per_run"):
        head.execute("too many")


def test_head_agent_orders_tasks_by_dependencies():
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: task.task_id)
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [
            AgentTask("second", "work", task_id="second", depends_on=("first",)),
            AgentTask("first", "work", task_id="first"),
        ],
    )
    head.create_specialist(AgentSpec("Worker", "Execute work", ("work",)))
    results = head.execute("run graph")
    assert [item.output for item in results] == ["first", "second"]


def test_head_agent_rejects_cyclic_or_missing_dependencies():
    head, _ = make_head()
    head.planner = lambda goal: [
        AgentTask("a", "x", task_id="a", depends_on=("b",)),
        AgentTask("b", "x", task_id="b", depends_on=("a",)),
    ]
    with pytest.raises(ValueError, match="cycle"):
        head.execute("cycle")
    head.planner = lambda goal: [
        AgentTask("a", "x", task_id="a", depends_on=("missing",)),
    ]
    with pytest.raises(ValueError, match="unknown task dependencies"):
        head.execute("missing dependency")


def test_failed_dependency_prevents_dependent_agent_execution():
    registry = AgentRegistry()
    calls = []
    def execute(task):
        calls.append(task.task_id)
        if task.task_id == "first":
            raise RuntimeError("intentional first-task failure")
        return task.task_id
    factory = AgentFactory(registry, lambda spec: execute)
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [
            AgentTask("first", "work", task_id="first"),
            AgentTask("second", "work", task_id="second", depends_on=("first",)),
        ],
    )
    head.create_specialist(AgentSpec("Worker", "Execute work", ("work",)))
    results = head.execute("run dependent tasks")
    assert calls == ["first"]
    assert results[0].success is False
    assert "dependency failed" in results[1].error


def test_head_agent_maintenance_runs_only_when_health_is_degraded():
    from uri_core.health import HealthMonitor
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: task.goal)
    monitor = HealthMonitor()
    monitor.register("database", lambda: True)
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [AgentTask(goal, "maintenance")],
    )
    head.create_specialist(AgentSpec("Maintainer", "Inspect systems", ("maintenance",)))
    report, results = head.maintain("Review system health", monitor)
    assert report.status.value == "healthy"
    assert results == ()

    monitor.register("gateway", lambda: False)
    report, results = head.maintain("Repair system health", monitor)
    assert report.status.value == "degraded"
    assert results[0].success
    assert "Current subsystem health findings" in results[0].output


def test_head_agent_does_not_bypass_approval_for_maintenance_changes():
    from uri_core.health import HealthMonitor
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: "patch")
    monitor = HealthMonitor()
    monitor.register("core", lambda: False)
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [AgentTask(goal, "maintenance", ActionClass.MODIFY_SYSTEM)],
    )
    head.create_specialist(AgentSpec("Maintainer", "Upgrade system", ("maintenance",)))
    with pytest.raises(ApprovalRequired):
        head.maintain("Upgrade failed component", monitor)
