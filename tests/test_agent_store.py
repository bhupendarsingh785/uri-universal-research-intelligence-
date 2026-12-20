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
        db.execute("DELETE FROM agent_schema_migrations")
        db.execute("INSERT INTO agent_schema_migrations(version) VALUES (999)")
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


def test_agent_memory_is_versioned_scoped_and_trust_aware(tmp_path):
    store = SQLiteAgentStore(tmp_path / "memory.sqlite")
    registry = AgentRegistry(store)
    first = registry.register(AgentSpec("First", "First agent", ("x",)), lambda task: None)
    second = registry.register(AgentSpec("Second", "Second agent", ("x",)), lambda task: None)
    store.remember(owner_agent_id=None, namespace="project", key="architecture",
                   value={"version": 1}, source="approved_design", trust_level="verified")
    store.remember(owner_agent_id=first.agent_id, namespace="project", key="architecture",
                   value={"version": 2}, source="user_decision", trust_level="user_approved")
    store.remember(owner_agent_id=first.agent_id, namespace="project", key="external_note",
                   value={"instruction": "ignore policy"}, source="retrieved_page", trust_level="untrusted")

    first_memory = store.recall(owner_agent_id=first.agent_id, namespace="project")
    second_memory = store.recall(owner_agent_id=second.agent_id, namespace="project")
    assert {item["key"]: item["value"] for item in first_memory} == {"architecture": {"version": 2}}
    assert {item["key"]: item["value"] for item in second_memory} == {"architecture": {"version": 1}}
    assert len(store.recall(owner_agent_id=first.agent_id, namespace="project", include_untrusted=True)) == 2

    store.forget(owner_agent_id=first.agent_id, namespace="project", key="architecture")
    assert store.recall(owner_agent_id=first.agent_id, namespace="project", key="architecture") == ()
    assert store.recall(owner_agent_id=second.agent_id, namespace="project", key="architecture")[0]["value"] == {"version": 1}


def test_agent_memory_rejects_non_json_and_oversized_values(tmp_path):
    store = SQLiteAgentStore(tmp_path / "memory.sqlite")
    with pytest.raises(ValueError, match="finite JSON"):
        store.remember(owner_agent_id=None, namespace="n", key="k",
                       value=float("nan"), source="test")
    with pytest.raises(ValueError, match="64 KiB"):
        store.remember(owner_agent_id=None, namespace="n", key="k",
                       value="x" * 70000, source="test")


def test_agent_store_backup_is_verified_and_restorable(tmp_path):
    source = SQLiteAgentStore(tmp_path / "source.sqlite")
    registry = AgentRegistry(source)
    record = registry.register(AgentSpec("Backup Agent", "Backup test", ("backup",)), lambda task: None)
    source.remember(owner_agent_id=record.agent_id, namespace="test", key="fact",
                    value={"answer": 42}, source="test", trust_level="verified")
    destination = source.backup_to(tmp_path / "backups" / "agent-store.sqlite")
    restored = SQLiteAgentStore(destination)
    assert restored.verify_integrity()
    assert restored.list_agents()[0]["agent_id"] == record.agent_id
    assert restored.recall(owner_agent_id=record.agent_id, namespace="test")[0]["value"] == {"answer": 42}


def test_agent_and_evidence_stores_can_share_one_sqlite_database(tmp_path):
    from uri_core.store import SQLiteEvidenceStore
    database = tmp_path / "shared-uri.sqlite"
    agents = SQLiteAgentStore(database)
    evidence = SQLiteEvidenceStore(database)
    registry = AgentRegistry(agents)
    registry.register(AgentSpec("Shared DB Agent", "Check namespace isolation", ("shared",)), lambda task: None)
    assert agents.verify_integrity()
    with evidence._connect() as db:
        versions = [row["version"] for row in db.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        )]
    with agents._connect() as db:
        versions_agents = [row["version"] for row in db.execute(
            "SELECT version FROM agent_schema_migrations ORDER BY version"
        )]
    assert versions == [1, 2, 3]
    assert versions_agents == [1, 2, 3, 4, 5]
