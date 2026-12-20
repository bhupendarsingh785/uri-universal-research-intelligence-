from __future__ import annotations

from uri_core.agent_store import SQLiteAgentStore
from uri_core.agents import AgentFactory, AgentRegistry, AgentSpec, HeadAgent


def test_head_agent_resumes_interrupted_task_after_restart_with_original_context(tmp_path):
    database = tmp_path / "resume.sqlite"
    store = SQLiteAgentStore(database)
    registry = AgentRegistry(store)
    spec = AgentSpec("Resume Worker", "Restores persisted work", ("resume_capability",))
    first_factory = AgentFactory(registry, lambda agent_spec: lambda task: {"first": True})
    first_head = HeadAgent(registry=registry, factory=first_factory, planner=lambda goal: ())
    agent = first_head.create_specialist(spec)
    persisted = store.create_task_run(
        run_id="original-run", task_id="resume-task",
        goal="Continue structured research", capability="resume_capability",
        action_class="research", agent_id=agent.agent_id,
        context=(("tool", "research.execute_dsl"), ("source", "approved-plan")),
        max_attempts=3,
    )
    store.transition_task_run(
        persisted["task_run_id"], state="running", expected_state="pending",
        agent_id=agent.agent_id,
    )
    assert store.recover_interrupted_task_runs() == 1

    reopened_store = SQLiteAgentStore(database)
    reopened_registry = AgentRegistry(reopened_store)
    restored_factory = AgentFactory(
        reopened_registry,
        lambda agent_spec: lambda task: {
            "tool": dict(task.context)["tool"],
            "source": dict(task.context)["source"],
        },
    )
    restored_factory.restore(agent.agent_id)
    resumed_head = HeadAgent(
        registry=reopened_registry, factory=restored_factory, planner=lambda goal: ()
    )
    result = resumed_head.resume_task(persisted["task_run_id"])
    final = reopened_store.get_task_run(persisted["task_run_id"])

    assert result.success is True
    assert result.run_id == "original-run"
    assert final["state"] == "succeeded"
    assert final["attempt_count"] == 2
    assert final["context"] == (
        ("tool", "research.execute_dsl"), ("source", "approved-plan")
    )
    assert result.output == {
        "tool": "research.execute_dsl",
        "source": "approved-plan",
    }
