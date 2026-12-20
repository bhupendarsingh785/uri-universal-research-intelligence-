from __future__ import annotations

import pytest

from uri_core.agent_creator import AGENT_SPEC_SCHEMA, StructuredAgentCreator
from uri_core.agents import AgentFactory, AgentRegistry, AgentTask


def test_model_can_create_specialist_for_any_new_domain():
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: (spec.name, task.goal))
    def complete(system, prompt, schema):
        assert schema is AGENT_SPEC_SCHEMA
        assert "quantum_biology" in prompt
        return {
            "name": "Quantum Biology Specialist",
            "purpose": "Study quantum effects in biological systems",
            "capabilities": ["quantum_biology", "molecular_simulation"],
            "version": "1.0.0",
            "tools": ["paper_search"],
            "max_concurrent_tasks": 2,
        }
    creator = StructuredAgentCreator(complete, factory, lambda: ["paper_search", "dataset_read"])
    agent = creator.create_for_goal("Research quantum_biology")
    assert agent.spec.capabilities == ("quantum_biology", "molecular_simulation")
    assert agent.spec.tools == ("paper_search",)
    assert agent.executor(AgentTask("check", "quantum_biology"))[0] == "Quantum Biology Specialist"


def test_model_cannot_grant_unregistered_tools():
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: None)
    response = {
        "name": "Bad Agent", "purpose": "test", "capabilities": ["new_domain"],
        "version": "1.0", "tools": ["delete_everything"], "max_concurrent_tasks": 1,
    }
    creator = StructuredAgentCreator(lambda *_: response, factory, lambda: ["read_only"])
    with pytest.raises(PermissionError, match="outside"):
        creator.create_for_goal("create specialist")


def test_agent_creator_rejects_invalid_model_contract():
    registry = AgentRegistry()
    factory = AgentFactory(registry, lambda spec: lambda task: None)
    creator = StructuredAgentCreator(lambda *_: {"name": "missing fields"}, factory, lambda: [])
    with pytest.raises(ValueError, match="missing or unexpected"):
        creator.create_for_goal("create specialist")
