from __future__ import annotations
import os
from concurrent.futures import ThreadPoolExecutor
import pytest
from uri_core.worker_queue import PersistentWorker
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
    lease=queue.claim("worker")
    assert lease is not None
    queue.complete(lease,{"safe_task_done":True})
    queue.enqueue(run_id="unsafe",task_id="external",goal="write",capability="c",
                  action_class="external_side_effect")
    assert queue.claim("worker") is None

def test_postgres_concurrent_workers_cannot_claim_same_task(queue):
    task=queue.enqueue(run_id="concurrent",task_id="one",goal="one",capability="research",
                       action_class="research")
    with ThreadPoolExecutor(max_workers=2) as pool:
        leases=list(pool.map(lambda worker:queue.claim(worker),("worker-a","worker-b")))
    claimed=[lease for lease in leases if lease is not None]
    assert len(claimed)==1
    assert claimed[0].task_run_id==task["task_run_id"]

def test_postgres_expired_lease_requeues_safe_task_with_new_fence(queue):
    task=queue.enqueue(run_id="expiry",task_id="one",goal="one",capability="research",
                       action_class="research",max_attempts=3)
    old=queue.claim("old-worker",lease_seconds=30)
    with queue._connect() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE uri_worker_tasks SET lease_expires_at=NOW()-INTERVAL '1 minute' WHERE task_run_id=%s",
                        (task["task_run_id"],))
    assert queue.reap_expired()==1
    new=queue.claim("new-worker",lease_seconds=30)
    assert new.fencing_token>old.fencing_token
    with pytest.raises(LeaseLost):
        queue.complete(old,{"stale":True})
    assert queue.complete(new,{"fresh":True})["state"]=="succeeded"

def test_persistent_worker_runs_on_postgres_queue(queue):
    task=queue.enqueue(run_id="persistent",task_id="one",goal="worker goal",
                       capability="research",action_class="research")
    worker=PersistentWorker(queue,"postgres-worker",
        lambda payload,lease_context:{"goal":payload["goal"]},idle_seconds=0.05)
    assert worker.run_once() is True
    assert worker.run_once() is False
    assert queue.get(task["task_run_id"])["state"]=="succeeded"

def test_postgres_restarts_entire_dag_run_after_safe_worker_crash(queue):
    parent=queue.enqueue(run_id="restart-dag",task_id="parent",goal="parent",capability="research",
                         action_class="research",max_attempts=3)
    child=queue.enqueue(run_id="restart-dag",task_id="child",goal="child",capability="research",
                        action_class="research",dependencies=("parent",),max_attempts=2)
    old=queue.claim("crashed-worker",lease_seconds=30)
    assert old.task_run_id==parent["task_run_id"]
    with queue._connect() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE uri_worker_tasks SET lease_expires_at=NOW()-INTERVAL '1 minute' WHERE task_run_id=%s",
                        (parent["task_run_id"],))
    recovered=queue.recover_run("restart-dag")
    assert recovered["state"]=="pending" and recovered["reaped_leases"]==1
    new=queue.claim("replacement-worker")
    assert new.task_run_id==parent["task_run_id"] and new.fencing_token>old.fencing_token
    queue.complete(new,{"parent":"done"})
    child_lease=queue.claim("child-worker")
    assert child_lease.task_run_id==child["task_run_id"]
    queue.complete(child_lease,{"child":"done"})
    assert queue.summarize_run("restart-dag")["state"]=="succeeded"

def test_postgres_run_recovery_quarantines_unsafe_expired_work(queue):
    unsafe=queue.enqueue(run_id="unsafe-dag",task_id="unsafe",goal="unsafe",
                         capability="ops",action_class="external_side_effect")
    child=queue.enqueue(run_id="unsafe-dag",task_id="child",goal="child",capability="research",
                        action_class="research",dependencies=("unsafe",))
    with queue._connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""UPDATE uri_worker_tasks SET state='running',attempt_count=1,
                lease_owner='dead-worker',lease_expires_at=NOW()-INTERVAL '1 minute'
                WHERE task_run_id=%s""",(unsafe["task_run_id"],))
    recovered=queue.recover_run("unsafe-dag")
    assert recovered["state"]=="interrupted"
    assert queue.get(unsafe["task_run_id"])["state"]=="interrupted"
    assert queue.get(child["task_run_id"])["state"]=="blocked"
