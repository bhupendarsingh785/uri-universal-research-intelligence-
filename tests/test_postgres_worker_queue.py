from __future__ import annotations
import os
import pytest
from uri_core.postgres_queue import PostgresWorkerQueue
from uri_core.worker_queue import LeaseLost

DSN=os.environ.get("URI_TEST_POSTGRES_DSN")
pytestmark=pytest.mark.skipif(not DSN,reason="PostgreSQL integration DSN not configured")

@pytest.fixture()
def queue():
    result=PostgresWorkerQueue(DSN)
    result.migrate()
    with result._connect() as conn:
        with conn.cursor() as cur: cur.execute("TRUNCATE uri_worker_events,uri_worker_tasks CASCADE")
    return result

def test_postgres_claim_heartbeat_fencing_and_completion(queue):
    task=queue.enqueue(run_id="pg-run",task_id="one",goal="test",capability="research",
                       action_class="research",max_attempts=2)
    lease=queue.claim("worker-a",lease_seconds=30)
    assert lease and lease.task_run_id==task["task_run_id"]
    queue.heartbeat(lease,lease_seconds=30)
    result=queue.complete(lease,{"ok":True})
    assert result["state"]=="succeeded"
    with pytest.raises(LeaseLost): queue.complete(lease,{"stale":True})

def test_postgres_skip_locked_prevents_duplicate_claims(queue):
    queue.enqueue(run_id="pg-run",task_id="one",goal="test",capability="research",
                  action_class="research",max_attempts=2)
    first=queue.claim("worker-a")
    assert first is not None
    assert queue.claim("worker-b") is None

def test_postgres_dag_dependencies_and_failed_parent_block(queue):
    parent=queue.enqueue(run_id="pg-dag",task_id="parent",goal="parent",capability="research",
                          action_class="research",max_attempts=2)
    child=queue.enqueue(run_id="pg-dag",task_id="child",goal="child",capability="research",
                        action_class="research",dependencies=("parent",),max_attempts=2)
    lease=queue.claim("worker")
    assert lease.task_run_id==parent["task_run_id"]
    assert queue.claim("worker-2") is None
    failed=queue.fail(lease,error="bad request",error_class="permanent")
    assert failed["state"]=="failed"
    assert queue.reconcile_dependencies()==1
    assert queue.get(child["task_run_id"])["state"]=="blocked"

def test_postgres_idempotency_and_unsafe_action_restriction(queue):
    first=queue.enqueue(run_id="idemp",task_id="x",goal="g",capability="c",
                        action_class="research",idempotency_key="key")
    same=queue.enqueue(run_id="idemp",task_id="x",goal="g",capability="c",
                       action_class="research",idempotency_key="key")
    assert same["task_run_id"]==first["task_run_id"]
    with pytest.raises(ValueError):
        queue.enqueue(run_id="idemp",task_id="x",goal="other",capability="c",
                      action_class="research",idempotency_key="key")
    queue.enqueue(run_id="unsafe",task_id="external",goal="write",capability="c",
                  action_class="external_side_effect")
    assert queue.claim("worker") is None
