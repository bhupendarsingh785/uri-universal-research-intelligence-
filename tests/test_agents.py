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
