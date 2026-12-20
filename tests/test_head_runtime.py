from __future__ import annotations

from uri_core.agent_tools import ToolDefinition
from uri_core.agents import ActionClass, AgentSpec
from uri_core.head_runtime import create_head_agent_runtime


def test_head_agent_runtime_composes_durable_components_without_network(tmp_path):
    runtime = create_head_agent_runtime(
        database=str(tmp_path / "uri.sqlite"),
        model="deployment-selected-model",
        executor_builder=lambda spec: lambda task: task.goal,
        api_key_env="URI_TEST_RUNTIME_KEY",
    )
    runtime.tools.register(ToolDefinition("paper_search", "Search papers", ActionClass.RESEARCH, lambda: []))
    created = runtime.factory.create(AgentSpec(
        "Researcher", "Research papers", ("paper_research",), tools=("paper_search",)
    ))
    assert runtime.registry.get(created.agent_id).spec.name == "Researcher"
    assert runtime.tools.names() == ("paper_search",)
    assert runtime.store.list_agents()[0]["name"] == "Researcher"
    assert runtime.head.registry is runtime.registry
    assert runtime.head.factory is runtime.factory
    assert runtime.health.run().status.value == "healthy"

def test_head_runtime_accepts_provider_neutral_model_router(tmp_path):
    from uri_core.model_router import ModelRoute, ModelRouter
    router = ModelRouter((ModelRoute("test-route", lambda *args: {"tasks": []}),))
    runtime = create_head_agent_runtime(
        database=str(tmp_path / "router.sqlite"),
        model="unused-when-router-injected",
        executor_builder=lambda spec: lambda task: task.goal,
        model_complete=router,
    )
    assert runtime.model_client is router
    assert runtime.head.planner("test") == ()
