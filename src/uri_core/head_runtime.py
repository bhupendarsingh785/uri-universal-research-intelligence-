"""Composition root for a configured URI Head Agent runtime."""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Callable

from .agent_creator import StructuredAgentCreator
from .agent_store import SQLiteAgentStore
from .agent_tools import ToolRegistry
from .agents import AgentFactory, AgentRegistry, AgentTask, HeadAgent
from .health import HealthMonitor
from .model_planner import StructuredPlanner
from .openai_adapter import OpenAIResponsesClient


@dataclass(frozen=True, slots=True)
class HeadAgentRuntime:
    head: HeadAgent
    registry: AgentRegistry
    factory: AgentFactory
    tools: ToolRegistry
    creator: StructuredAgentCreator
    health: HealthMonitor
    store: SQLiteAgentStore
    model_client: Callable


def create_head_agent_runtime(
    *,
    database: str,
    model: str,
    executor_builder: Callable | None = None,
    approval_callback: Callable[[AgentTask], bool] | None = None,
    verifier: Callable[[AgentTask, object], bool] | None = None,
    api_key_env: str = "OPENAI_API_KEY",
    model_complete: Callable | None = None,
    max_tasks_per_run: int = 64,
) -> HeadAgentRuntime:
    """Wire durable registry, model planner/creator, scoped tools and health.

    No network request occurs during construction. The model key is read from
    the configured environment variable only when the first model call occurs.
    """
    if not isinstance(database, str) or not database.strip():
        raise ValueError("database must be a non-empty path")
    if executor_builder is not None and not callable(executor_builder):
        raise TypeError("executor_builder must be callable or None")
    if model_complete is not None and not callable(model_complete):
        raise TypeError("model_complete must be callable or None")
    store = SQLiteAgentStore(database)
    registry = AgentRegistry(store)
    tools = ToolRegistry(registry, approval_callback=approval_callback)

    def default_executor_builder(spec):
        def execute(task):
            context = dict(task.context)
            tool_name = context.pop("tool", None)
            arguments_json = context.pop("arguments_json", "{}")
            if context:
                raise ValueError("tool task context contains unsupported fields")
            if not isinstance(tool_name, str) or not tool_name:
                raise ValueError("tool task must declare a registered tool name")
            if not isinstance(arguments_json, str):
                raise ValueError("tool arguments_json must be a string")
            try:
                arguments = json.loads(arguments_json)
            except json.JSONDecodeError as exc:
                raise ValueError("tool arguments_json is invalid JSON") from exc
            if not isinstance(arguments, dict):
                raise ValueError("tool arguments_json must decode to an object")
            agent = registry.get_by_name(spec.name)
            return tools.invoke(agent.agent_id, tool_name, **arguments)
        return execute

    factory = AgentFactory(registry, executor_builder or default_executor_builder)
    model_client = model_complete or OpenAIResponsesClient(model=model, api_key_env=api_key_env)

    def planner_complete(system_prompt, user_prompt, schema):
        catalogue = ", ".join(tools.names())
        tool_guidance = (
            "\\nTrusted registered tools: " + (catalogue or "(none)") +
            "\\nWhen a task needs a tool, context must contain exactly the pairs "
            "tool=<exact registered tool name> and arguments_json=<JSON object string>. "
            "Never invent a tool name or bypass the tool registry."
        )
        return model_client(system_prompt + tool_guidance, user_prompt, schema)

    planner = StructuredPlanner(planner_complete, max_tasks=max_tasks_per_run)
    creator = StructuredAgentCreator(model_client, factory, tools.names)
    health = HealthMonitor()
    health.register(
        "agent_store_integrity",
        lambda: store.verify_integrity(),
    )
    head = HeadAgent(
        registry=registry,
        factory=factory,
        planner=planner,
        approval_callback=approval_callback,
        verifier=verifier,
        agent_creator=lambda goal, capability: creator.create_for_goal(
            goal, required_capability=capability
        ),
        max_tasks_per_run=max_tasks_per_run,
    )
    return HeadAgentRuntime(
        head=head, registry=registry, factory=factory, tools=tools,
        creator=creator, health=health, store=store, model_client=model_client,
    )
