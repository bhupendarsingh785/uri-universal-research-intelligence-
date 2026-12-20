from __future__ import annotations

import pytest

from uri_core.agent_tools import ToolDefinition, ToolRegistry
from uri_core.agents import (
    ActionClass, AgentFactory, AgentRegistry, AgentSpec, AgentState,
    ApprovalRequired,
)


def setup_agent(tools):
    agents = AgentRegistry()
    factory = AgentFactory(agents, lambda spec: lambda task: None)
    record = factory.create(AgentSpec("Scoped Agent", "Tool test", ("tool_test",), tools=tuple(tools)))
    return agents, record


def test_tool_registry_enforces_per_agent_allow_list():
    agents, record = setup_agent(("read_catalog",))
    tools = ToolRegistry(agents)
    tools.register(ToolDefinition("read_catalog", "Read catalog", ActionClass.READ, lambda: "data"))
    tools.register(ToolDefinition("delete_catalog", "Delete catalog", ActionClass.DESTRUCTIVE, lambda: "deleted"))
    assert tools.invoke(record.agent_id, "read_catalog") == "data"
    with pytest.raises(PermissionError, match="not authorized"):
        tools.invoke(record.agent_id, "delete_catalog")


def test_high_impact_tool_requires_explicit_approval():
    agents, record = setup_agent(("delete_record",))
    tools = ToolRegistry(agents)
    tools.register(ToolDefinition("delete_record", "Delete one record", ActionClass.DESTRUCTIVE, lambda: True))
    with pytest.raises(ApprovalRequired):
        tools.invoke(record.agent_id, "delete_record")
    allowed = ToolRegistry(agents, approval_callback=lambda task: True)
    allowed.register(ToolDefinition("delete_record", "Delete one record", ActionClass.DESTRUCTIVE, lambda: True))
    assert allowed.invoke(record.agent_id, "delete_record") is True


def test_tool_input_and_output_contracts_are_enforced():
    agents, record = setup_agent(("calculate",))
    tools = ToolRegistry(agents)
    tools.register(ToolDefinition(
        "calculate", "Calculate a positive integer", ActionClass.READ,
        lambda value: value * 2,
        input_validator=lambda args, kwargs: len(args) == 1 and isinstance(args[0], int) and args[0] > 0,
        output_validator=lambda result: isinstance(result, int) and result < 100,
    ))
    assert tools.invoke(record.agent_id, "calculate", 4) == 8
    with pytest.raises(ValueError, match="input"):
        tools.invoke(record.agent_id, "calculate", -1)
    with pytest.raises(ValueError, match="output"):
        tools.invoke(record.agent_id, "calculate", 60)


def test_failed_or_disabled_agents_cannot_invoke_tools():
    agents, record = setup_agent(("read",))
    tools = ToolRegistry(agents)
    tools.register(ToolDefinition("read", "Read", ActionClass.READ, lambda: "ok"))
    agents.set_state(record.agent_id, AgentState.DISABLED)
    with pytest.raises(PermissionError, match="not active"):
        tools.invoke(record.agent_id, "read")


def test_tool_handlers_cannot_be_silently_replaced():
    agents, _ = setup_agent(("read",))
    tools = ToolRegistry(agents)
    definition = ToolDefinition("read", "Read", ActionClass.READ, lambda: "first")
    tools.register(definition)
    with pytest.raises(ValueError, match="already registered"):
        tools.register(definition)


def test_tool_handler_failure_is_audited():
    agents, record = setup_agent(("unstable",))
    tools = ToolRegistry(agents)
    def fail():
        raise RuntimeError("provider unavailable")
    tools.register(ToolDefinition("unstable", "Unstable tool", ActionClass.READ, fail))
    with pytest.raises(RuntimeError, match="unavailable"):
        tools.invoke(record.agent_id, "unstable")
