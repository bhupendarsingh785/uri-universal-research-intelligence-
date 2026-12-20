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
    model_client: OpenAIResponsesClient


def create_head_agent_runtime(
    *,
    database: str,
    model: str,
    executor_builder: Callable | None = None,
    approval_callback: Callable[[AgentTask], bool] | None = None,
    verifier: Callable[[AgentTask, object], bool] | None = None,
    api_key_env: str = "OPENAI_API_KEY",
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
    store = SQLiteAgentStore(database)
    registry = AgentRegistry(store)
    tools = ToolRegistry(registry, approval_callback=approval_callback)
    factory = AgentFactory(registry, executor_builder)
    model_client = OpenAIResponsesClient(model=model, api_key_env=api_key_env)
    planner = StructuredPlanner(model_client, max_tasks=max_tasks_per_run)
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
        max_tasks_per_run=max_tasks_per_run,
    )
    return HeadAgentRuntime(
        head=head, registry=registry, factory=factory, tools=tools,
        creator=creator, health=health, store=store, model_client=model_client,
    )
