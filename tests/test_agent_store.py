from __future__ import annotations

import pytest

from uri_core.agent_store import SQLiteAgentStore
from uri_core.agents import AgentFactory, AgentRegistry, AgentSpec, AgentTask, HeadAgent


def test_agent_specs_and_outcomes_survive_registry_restart(tmp_path):
    path = tmp_path / "agents.sqlite"
    store = SQLiteAgentStore(path)
    registry = AgentRegistry(store)
    factory = AgentFactory(registry, lambda spec: lambda task: {"done": task.goal})
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [AgentTask(goal, "quantum_gravity")],
    )
    record = head.create_specialist(AgentSpec(
        "Quantum Gravity", "Research quantum gravity",
        ("quantum_gravity",), version="2.1.0", tools=("paper_search",),
    ))
    assert head.execute("Compare approaches")[0].success

    reopened_store = SQLiteAgentStore(path)
    reopened_registry = AgentRegistry(reopened_store)
    restored = reopened_registry.get(record.agent_id)
    assert restored.spec.version == "2.1.0"
    assert restored.spec.tools == ("paper_search",)
    assert restored.completed_tasks == 1
    assert restored.executor is None

    restored_factory = AgentFactory(
        reopened_registry, lambda spec: lambda task: {"restored": task.goal}
    )
    restored_factory.restore(record.agent_id)
    reopened_head = HeadAgent(
        registry=reopened_registry, factory=restored_factory,
        planner=lambda goal: [AgentTask(goal, "quantum_gravity")],
    )
    result = reopened_head.execute("Resume after restart")
    assert result[0].success
    assert reopened_registry.get(record.agent_id).completed_tasks == 2
    assert len(reopened_store.events(record.agent_id)) >= 5


def test_agent_store_refuses_future_schema(tmp_path):
    path = tmp_path / "future.sqlite"
    store = SQLiteAgentStore(path)
    import sqlite3
    with sqlite3.connect(path) as db:
        db.execute("UPDATE schema_migrations SET version=999")
    with pytest.raises(RuntimeError, match="newer"):
        SQLiteAgentStore(path)


def test_agent_store_validates_event_pagination(tmp_path):
    store = SQLiteAgentStore(tmp_path / "agents.sqlite")
    with pytest.raises(ValueError):
        store.events(limit=0)


def test_agent_store_supports_shared_in_memory_database():
    store = SQLiteAgentStore(":memory:")
    registry = AgentRegistry(store)
    factory = AgentFactory(registry, lambda spec: lambda task: "ok")
    head = HeadAgent(
        registry=registry, factory=factory,
        planner=lambda goal: [AgentTask(goal, "memory_test")],
    )
    record = head.create_specialist(AgentSpec("Memory Test", "Test memory", ("memory_test",)))
    assert head.execute("check")[0].success
    assert store.list_agents()[0]["agent_id"] == record.agent_id
