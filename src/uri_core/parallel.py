"""Bounded, dependency-aware parallel execution for the URI Head Agent."""
from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import replace
from threading import Condition, RLock
from typing import Any
from uuid import uuid4

from .agents import (
    AgentRecord, AgentResult, AgentState, AgentTask,
    TaskCancellationToken, TaskCancelled,
)


class ParallelHeadAgent:
    """Opt-in thread scheduler; existing sequential HeadAgent behavior is unchanged."""

    def __init__(self, head_agent: Any, *, max_workers: int = 4) -> None:
        from .agents import HeadAgent
        if not isinstance(head_agent, HeadAgent):
            raise TypeError("head_agent must be a HeadAgent")
        if isinstance(max_workers, bool) or not isinstance(max_workers, int) or not 1 <= max_workers <= 64:
            raise ValueError("max_workers must be an integer between 1 and 64")
        self.head_agent = head_agent
        self.max_workers = max_workers
        self._lock = RLock()
        self._condition = Condition(self._lock)
        self._active: dict[str, int] = {}
        self._failed_agents: set[str] = set()

    def _reserve_agent(self, capability: str) -> AgentRecord | None:
        registry = self.head_agent.registry
        with self._condition:
            while True:
                candidates = []
                temporarily_busy = False
                for agent_id, _, state, _, _ in registry.snapshot():
                    record = registry.get(agent_id)
                    if state not in {AgentState.READY.value, AgentState.RUNNING.value}:
                        continue
                    if record.executor is None or agent_id in self._failed_agents:
                        continue
                    if not any(c.casefold() == capability.casefold() for c in record.spec.capabilities):
                        continue
                    active = self._active.get(agent_id, 0)
                    if active >= record.spec.max_concurrent_tasks:
                        temporarily_busy = True
                        continue
                    candidates.append((active, record.spec.name.casefold(), record))
                if candidates:
                    _, _, selected = min(candidates, key=lambda item: (item[0], item[1]))
                    self._active[selected.agent_id] = self._active.get(selected.agent_id, 0) + 1
                    registry.set_state(selected.agent_id, AgentState.RUNNING)
                    return selected
                if not temporarily_busy:
                    return None
                self._condition.wait()

    def _release_agent(self, record: AgentRecord, *, failed: bool = False) -> None:
        registry = self.head_agent.registry
        with self._condition:
            if failed:
                self._failed_agents.add(record.agent_id)
            remaining = max(0, self._active.get(record.agent_id, 1) - 1)
            if remaining:
                self._active[record.agent_id] = remaining
                if failed:
                    registry.set_state(record.agent_id, AgentState.FAILED)
            else:
                self._active.pop(record.agent_id, None)
                registry.set_state(
                    record.agent_id,
                    AgentState.FAILED if record.agent_id in self._failed_agents else AgentState.READY,
                )
            self._condition.notify_all()

    def execute(self, goal: str) -> tuple[AgentResult, ...]:
        head = self.head_agent
        if not isinstance(goal, str) or not goal.strip():
            raise ValueError("goal must be a non-empty string")
        planned = tuple(head.planner(goal.strip()))
        if len(planned) > head.max_tasks_per_run:
            raise ValueError("planner exceeded max_tasks_per_run")
        if any(not isinstance(task, AgentTask) for task in planned):
            raise TypeError("planner must return only AgentTask values")
        ordered = head._order_tasks(planned)
        if not ordered:
            return ()
        run_id = str(uuid4())
        task_by_key: dict[str, AgentTask] = {}
        keys: dict[int, str] = {}
        for index, task in enumerate(ordered):
            key = task.task_id or f"__uri_internal_task_{index + 1:04d}"
            task_by_key[key] = task
            keys[id(task)] = key

        store = head.registry.store
        records: dict[str, dict[str, Any]] = {}
        if store is not None:
            for task in ordered:
                key = keys[id(task)]
                records[key] = store.create_task_run(
                    run_id=run_id, task_id=key, goal=task.goal,
                    capability=task.capability, action_class=task.action_class.value,
                    dependencies=task.depends_on, context=task.context, max_attempts=3,
                )

        outcomes: dict[str, bool] = {}
        results: dict[str, AgentResult] = {}
        pending = set(task_by_key)
        running: dict[Future[AgentResult], str] = {}

        def finish_pending(key: str, state: str, error: str) -> None:
            task = task_by_key[key]
            task_run_id = records[key]["task_run_id"] if key in records else None
            if store is not None and task_run_id:
                store.transition_task_run(task_run_id, state=state, expected_state="pending", error=error)
            results[key] = AgentResult("", task.goal, False, error=error,
                                       task_run_id=task_run_id, run_id=run_id)
            outcomes[key] = False
            pending.discard(key)

        def run_one(key: str) -> AgentResult:
            task = task_by_key[key]
            task_run_id = records[key]["task_run_id"] if key in records else None

            def persist(state: str, expected: str, **kwargs: Any) -> None:
                if store is not None and task_run_id:
                    store.transition_task_run(task_run_id, state=state, expected_state=expected, **kwargs)

            try:
                if task.action_class in head._APPROVAL_CLASSES:
                    if head.approval_callback is None or not head.approval_callback(task):
                        persist("blocked", "pending", error="explicit approval was not granted")
                        return AgentResult("", task.goal, False, error="explicit approval was not granted",
                                           task_run_id=task_run_id, run_id=run_id)
                record = self._reserve_agent(task.capability)
                if record is None and head.agent_creator is not None:
                    try:
                        with self._lock:
                            created = head.agent_creator(task.goal, task.capability)
                        if isinstance(created, AgentRecord) and any(
                            item.casefold() == task.capability.casefold()
                            for item in created.spec.capabilities
                        ):
                            record = self._reserve_agent(task.capability)
                    except Exception as exc:
                        persist("failed", "pending", error=f"specialist creation failed: {type(exc).__name__}")
                        return AgentResult("", task.goal, False,
                            error=f"specialist creation failed: {type(exc).__name__}",
                            task_run_id=task_run_id, run_id=run_id)
                if record is None:
                    persist("failed", "pending", error="no ready specialist")
                    return AgentResult("", task.goal, False, error="no ready specialist",
                                       task_run_id=task_run_id, run_id=run_id)

                failed = False
                try:
                    persist("running", "pending", agent_id=record.agent_id)
                    head.audit_log.append(("task_started", record.agent_id, task.goal))
                    head.registry.audit("task_started", record.agent_id, task.goal)
                    execution_task = task
                    token = None
                    if store is not None and task_run_id:
                        token = TaskCancellationToken(store, task_run_id)
                        execution_task = replace(task, cancellation_token=token)
                        token.raise_if_cancelled()
                    output = record.executor(execution_task)
                    if token is not None:
                        token.raise_if_cancelled()
                    if head.verifier is not None and not head.verifier(execution_task, output):
                        raise ValueError("task output failed verification")
                    persist("succeeded", "running", agent_id=record.agent_id, output=output)
                    head.registry.record_task(record.agent_id, success=True, task_goal=task.goal)
                    head.audit_log.append(("task_verified", record.agent_id, task.goal))
                    return AgentResult(record.agent_id, task.goal, True, output=output,
                                       task_run_id=task_run_id, run_id=run_id)
                except Exception as exc:
                    cancelled = isinstance(exc, TaskCancelled)
                    failed = not cancelled
                    error = "task cancelled" if cancelled else str(exc)[:12000]
                    if store is not None and task_run_id:
                        current = store.get_task_run(task_run_id)
                        if current["state"] == "running":
                            persist("cancelled" if cancelled else "failed", "running",
                                    agent_id=record.agent_id, error=error)
                    if not cancelled:
                        head.registry.record_task(record.agent_id, success=False,
                                                  task_goal=task.goal, error=error)
                    head.audit_log.append(("task_cancelled" if cancelled else "task_failed",
                                           record.agent_id, task.goal))
                    return AgentResult(record.agent_id, task.goal, False, error=error,
                                       task_run_id=task_run_id, run_id=run_id)
                finally:
                    self._release_agent(record, failed=failed)
            except Exception as exc:
                error = str(exc)[:12000]
                if store is not None and task_run_id:
                    current = store.get_task_run(task_run_id)
                    if current["state"] == "pending":
                        persist("failed", "pending", error=error)
                return AgentResult("", task.goal, False, error=error,
                                   task_run_id=task_run_id, run_id=run_id)

        with ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="uri-agent") as pool:
            while pending or running:
                progressed = False
                for key in tuple(pending):
                    task = task_by_key[key]
                    failed_dependencies = [dep for dep in task.depends_on if dep in outcomes and not outcomes[dep]]
                    if failed_dependencies:
                        finish_pending(key, "blocked", "dependency failed: " + ", ".join(failed_dependencies))
                        progressed = True
                    elif all(outcomes.get(dep) is True for dep in task.depends_on):
                        if len(running) >= self.max_workers:
                            break
                        pending.remove(key)
                        running[pool.submit(run_one, key)] = key
                        progressed = True
                if running and (len(running) >= self.max_workers or not progressed or not pending):
                    done, _ = wait(tuple(running), return_when=FIRST_COMPLETED)
                    for future in done:
                        key = running.pop(future)
                        result = future.result()
                        results[key] = result
                        outcomes[key] = result.success
                elif pending and not progressed and not running:
                    for key in tuple(pending):
                        finish_pending(key, "blocked", "scheduler could not satisfy dependencies")

        return tuple(results[key] for key in task_by_key)
