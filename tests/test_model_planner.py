from __future__ import annotations

import pytest

from uri_core.agents import ActionClass, AgentFactory, AgentRegistry, AgentSpec, HeadAgent
from uri_core.model_planner import StructuredPlanner, TASK_PLAN_SCHEMA


def test_structured_planner_creates_open_domain_task_graph():
    seen = {}
    def complete(system, goal, schema):
        seen["system"] = system
        seen["goal"] = goal
        seen["schema"] = schema
        return {"tasks": [
            {"task_id": "a", "goal": "Research quantum gravity", "capability": "quantum_gravity",
             "action_class": "research", "depends_on": [], "context": [{"key": "depth", "value": "expert"}]},
            {"task_id": "b", "goal": "Synthesize evidence", "capability": "evidence_synthesis",
             "action_class": "research", "depends_on": ["a"], "context": []},
        ]}
    planner = StructuredPlanner(complete)
    tasks = planner("  Explore quantum gravity  ")
    assert [task.capability for task in tasks] == ["quantum_gravity", "evidence_synthesis"]
    assert tasks[1].depends_on == ("a",)
    assert tasks[0].context == (("depth", "expert"),)
    assert seen["goal"] == "Explore quantum gravity"
    assert seen["schema"] is TASK_PLAN_SCHEMA


def test_structured_planner_rejects_extra_fields_and_invalid_action():
    planner = StructuredPlanner(lambda *_: {"tasks": [], "execute": True})
    with pytest.raises(ValueError, match="only a tasks"):
        planner("goal")
    planner = StructuredPlanner(lambda *_: {"tasks": [{
        "task_id": "a", "goal": "x", "capability": "x",
        "action_class": "unknown", "depends_on": [], "context": [],
    }]})
    with pytest.raises(ValueError, match="action_class"):
        planner("goal")


def test_structured_planner_rejects_unbounded_and_cyclic_plans():
    planner = StructuredPlanner(lambda *_: {"tasks": [
        {"task_id": str(i), "goal": "x", "capability": "x",
         "action_class": "research", "depends_on": [], "context": []} for i in range(3)
    ]}, max_tasks=2)
    with pytest.raises(ValueError, match="bounded"):
        planner("goal")
    planner = StructuredPlanner(lambda *_: {"tasks": [
        {"task_id": "a", "goal": "a", "capability": "x",
         "action_class": "research", "depends_on": ["b"], "context": []},
        {"task_id": "b", "goal": "b", "capability": "x",
         "action_class": "research", "depends_on": ["a"], "context": []},
    ]})
    with pytest.raises(ValueError, match="cycle"):
        planner("goal")


def test_structured_planner_can_drive_head_agent():
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: task.goal.upper())
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=StructuredPlanner(lambda *_: {"tasks": [{
            "task_id": "task-1", "goal": "research a topic", "capability": "any_new_domain",
            "action_class": "research", "depends_on": [], "context": [],
        }]}),
    )
    head.create_specialist(AgentSpec("Generalist", "Any domain", ("any_new_domain",)))
    assert head.execute("research a topic")[0].output == "RESEARCH A TOPIC"
