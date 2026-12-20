"""Scoped tool invocation boundary for URI specialist agents."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .agents import ActionClass, AgentRegistry, AgentState, AgentTask, ApprovalRequired


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    description: str
    action_class: ActionClass
    handler: Callable[..., Any] = field(repr=False, compare=False)
    input_validator: Callable[[tuple, dict], bool] | None = field(default=None, repr=False, compare=False)
    output_validator: Callable[[Any], bool] | None = field(default=None, repr=False, compare=False)
    version: str = "1.0.0"

    def __post_init__(self) -> None:
        for field_name in ("name", "description", "version"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
            object.__setattr__(self, field_name, value.strip())
        if not isinstance(self.action_class, ActionClass):
            raise TypeError("action_class must be an ActionClass")
        if not callable(self.handler):
            raise TypeError("handler must be callable")
        for validator in (self.input_validator, self.output_validator):
            if validator is not None and not callable(validator):
                raise TypeError("validators must be callable or None")


class ToolRegistry:
    """Exact-name tool catalogue with per-agent allow-list and action approvals.

    Only trusted application code registers handlers. Model output can select a
    registered tool but cannot register or replace executable handlers.
    """

    _APPROVAL_CLASSES = frozenset({
        ActionClass.MODIFY_SYSTEM,
        ActionClass.EXTERNAL_SIDE_EFFECT,
        ActionClass.DESTRUCTIVE,
    })

    def __init__(
        self,
        agents: AgentRegistry,
        *,
        approval_callback: Callable[[AgentTask], bool] | None = None,
    ) -> None:
        if not isinstance(agents, AgentRegistry):
            raise TypeError("agents must be an AgentRegistry")
        if approval_callback is not None and not callable(approval_callback):
            raise TypeError("approval_callback must be callable or None")
        self.agents = agents
        self.approval_callback = approval_callback
        self._tools: dict[str, ToolDefinition] = {}

    def names(self) -> tuple[str, ...]:
        """Return the exact trusted tool catalogue for agent-spec validation."""
        return tuple(sorted(self._tools))

    def register(self, definition: ToolDefinition) -> None:
        if not isinstance(definition, ToolDefinition):
            raise TypeError("definition must be a ToolDefinition")
        if definition.name in self._tools:
            raise ValueError(f"tool already registered: {definition.name}")
        self._tools[definition.name] = definition

    def invoke(self, agent_id: str, tool_name: str, *args: Any, **kwargs: Any) -> Any:
        agent = self.agents.get(agent_id)
        if agent.state not in {AgentState.READY, AgentState.RUNNING}:
            raise PermissionError("agent is not active")
        if tool_name not in agent.spec.tools:
            raise PermissionError(f"agent is not authorized for tool: {tool_name}")
        try:
            definition = self._tools[tool_name]
        except KeyError as exc:
            raise KeyError(f"tool is not registered: {tool_name}") from exc

        task = AgentTask(
            goal=f"Invoke tool {tool_name}",
            capability="tool_invocation",
            action_class=definition.action_class,
        )
        if definition.action_class in self._APPROVAL_CLASSES:
            if self.approval_callback is None or not self.approval_callback(task):
                self.agents.audit("tool_approval_denied", agent_id, tool_name)
                raise ApprovalRequired(f"approval required for tool: {tool_name}")

        if definition.input_validator is not None and not definition.input_validator(args, kwargs):
            self.agents.audit("tool_input_rejected", agent_id, tool_name)
            raise ValueError("tool input failed validation")
        self.agents.audit("tool_invocation_started", agent_id, tool_name)
        try:
            result = definition.handler(*args, **kwargs)
        except Exception:
            self.agents.audit("tool_invocation_failed", agent_id, tool_name)
            raise
        if definition.output_validator is not None and not definition.output_validator(result):
            self.agents.audit("tool_output_rejected", agent_id, tool_name)
            raise ValueError("tool output failed validation")
        self.agents.audit("tool_invocation_succeeded", agent_id, tool_name)
        return result
