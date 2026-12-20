"""Structured, provider-independent specialist-agent design and creation."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Iterable
from typing import Any

from .agents import AgentFactory, AgentRecord, AgentSpec


AGENT_SPEC_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "purpose", "capabilities", "version", "tools", "max_concurrent_tasks"],
    "properties": {
        "name": {"type": "string"},
        "purpose": {"type": "string"},
        "capabilities": {"type": "array", "items": {"type": "string"}},
        "version": {"type": "string"},
        "tools": {"type": "array", "items": {"type": "string"}},
        "max_concurrent_tasks": {"type": "integer"},
    },
}


class StructuredAgentCreator:
    """Uses an injected model adapter to design specialists for arbitrary domains.

    The model may invent any capability name. Tool access is restricted to the
    exact trusted tool catalogue supplied by the application. The model cannot
    register executable code or silently grant itself additional tools.
    """

    def __init__(
        self,
        complete: Callable[[str, str, Mapping[str, Any]], Mapping[str, Any]],
        factory: AgentFactory,
        available_tools: Callable[[], Iterable[str]],
    ) -> None:
        if not callable(complete) or not isinstance(factory, AgentFactory) or not callable(available_tools):
            raise TypeError("creator requires model adapter, AgentFactory and available-tools provider")
        self.complete = complete
        self.factory = factory
        self.available_tools = available_tools

    def create_for_goal(self, goal: str, *, required_capability: str | None = None) -> AgentRecord:
        if not isinstance(goal, str) or not goal.strip():
            raise ValueError("agent goal must be a non-empty string")
        if required_capability is not None and (
            not isinstance(required_capability, str) or not required_capability.strip()
        ):
            raise ValueError("required_capability must be a non-empty string or None")
        tools = self.available_tools()
        if isinstance(tools, (str, bytes)):
            raise TypeError("available_tools must return an iterable of tool names")
        trusted_tools = frozenset(tools)
        if any(not isinstance(item, str) or not item.strip() for item in trusted_tools):
            raise ValueError("tool catalogue contains an invalid tool name")
        system_prompt = (
            "Design one specialist agent for the stated task. Capabilities are "
            "open-ended: invent precise domain capability names as needed. If a required capability is supplied, include that exact capability string. Choose "
            "only tools from the supplied trusted catalogue. Do not generate code, "
            "credentials, or executable handlers. Return only the required JSON object."
        )
        user_prompt = (
            f"Goal: {goal.strip()}\\nRequired capability: {required_capability or 'none'}"
            f"\\nTrusted tool catalogue: " + ", ".join(sorted(trusted_tools))
        )
        response = self.complete(system_prompt, user_prompt, AGENT_SPEC_SCHEMA)
        if not isinstance(response, Mapping) or set(response) != set(AGENT_SPEC_SCHEMA["required"]):
            raise ValueError("agent design response has missing or unexpected fields")
        if not isinstance(response["capabilities"], list) or not isinstance(response["tools"], list):
            raise ValueError("capabilities and tools must be arrays")
        requested_tools = tuple(response["tools"])
        if not isinstance(response["name"], str) or len(response["name"]) > 120:
            raise ValueError("agent name must be a string of at most 120 characters")
        if not isinstance(response["purpose"], str) or len(response["purpose"]) > 2000:
            raise ValueError("agent purpose must be a string of at most 2000 characters")
        if any(tool not in trusted_tools for tool in requested_tools):
            raise PermissionError("agent design requested a tool outside the trusted catalogue")
        if required_capability is not None and required_capability.strip() not in response["capabilities"]:
            raise ValueError("agent design omitted the required task capability")
        spec = AgentSpec(
            name=response["name"],
            purpose=response["purpose"],
            capabilities=tuple(response["capabilities"]),
            version=response["version"],
            tools=requested_tools,
            max_concurrent_tasks=response["max_concurrent_tasks"],
        )
        return self.factory.create(spec)
