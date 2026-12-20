from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
import time
import pytest
from uri_core.agent_store import SQLiteAgentStore
from uri_core.worker_queue import LeaseLost,PersistentWorker,SQLiteWorkerQueue

def add_task(store,run="r",task_id="t",action="research",deps=(),attempts=3):
    return store.create_task_run(run_id=run,task_id=task_id,goal="test",
        capability="research",action_class=action,dependencies=deps,max_attempts=attempts)

def test_only_one_worker_claims_across_connections(tmp_path):
    path=tmp_path/"q.sqlite"; a=SQLiteWorkerQueue(SQLiteAgentStore(path)); b=SQLiteWorkerQueue(SQLiteAgentStore(path))
    row=add_task(a.store)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda pair:pair[0].claim(pair[1]),[(a,"a"),(b,"b")]))
    leases=[x for x in results if x]
    assert len(leases)==1 and leases[0].task_run_id==row["task_run_id"]

def test_fencing_rejects_expired_worker_after_reclaim(tmp_path):
    store=SQLiteAgentStore(tmp_path/"f.sqlite"); q=SQLiteWorkerQueue(store); row=add_task(store)
    old=q.claim("old",lease_seconds=1)
    with store._connect() as db:
        db.execute("UPDATE agent_task_runs SET lease_expires_at=? WHERE task_run_id=?",
            ((datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat(),row["task_run_id"]))
    assert q.reap_expired()==1
    new=q.claim("new",lease_seconds=10)
    assert new.fencing_token>old.fencing_token
    with pytest.raises(LeaseLost): q.complete(old,{"stale":True})
    assert q.complete(new,{"ok":True})["state"]=="succeeded"

def test_heartbeat_and_completion_require_current_lease(tmp_path):
    store=SQLiteAgentStore(tmp_path/"h.sqlite"); q=SQLiteWorkerQueue(store); add_task(store)
    lease=q.claim("w",lease_seconds=5); expiry=q.heartbeat(lease,lease_seconds=30)
    assert datetime.fromisoformat(expiry)>datetime.fromisoformat(lease.lease_expires_at)
    assert q.complete(lease,{"done":True})["state"]=="succeeded"

def test_transient_retry_is_bounded_and_permanent_failure_stops(tmp_path):
    store=SQLiteAgentStore(tmp_path/"r.sqlite"); q=SQLiteWorkerQueue(store)
    row=add_task(store,attempts=2); lease=q.claim("w")
    assert q.fail(lease,error="temporary",error_class="connection",
        retry_base_seconds=0,retry_max_seconds=0,jitter=False)["state"]=="pending"
    second=q.claim("w"); assert second.attempt_count==2
    assert q.fail(second,error="still down",error_class="timeout",
        retry_base_seconds=0,retry_max_seconds=0,jitter=False)["state"]=="failed"
    assert store.get_task_run(row["task_run_id"])["attempt_count"]==2

def test_unsafe_actions_are_not_automatically_claimed(tmp_path):
    store=SQLiteAgentStore(tmp_path/"u.sqlite"); q=SQLiteWorkerQueue(store)
    row=add_task(store,action="external_side_effect")
    assert q.claim("w") is None
    assert store.get_task_run(row["task_run_id"])["state"]=="pending"

def test_dependency_is_enforced_and_failed_parent_blocks_child(tmp_path):
    store=SQLiteAgentStore(tmp_path/"d.sqlite"); q=SQLiteWorkerQueue(store)
    parent=add_task(store,run="dag",task_id="parent")
    child=add_task(store,run="dag",task_id="child",deps=("parent",))
    lease=q.claim("w"); assert lease.task_run_id==parent["task_run_id"]
    assert q.claim("w2") is None
    assert q.fail(lease,error="invalid input",error_class="permanent")["state"]=="failed"
    assert q.reconcile_dependencies()==1
    assert store.get_task_run(child["task_run_id"])["state"]=="blocked"

def test_persistent_worker_processes_one_item(tmp_path):
    store=SQLiteAgentStore(tmp_path/"p.sqlite"); q=SQLiteWorkerQueue(store)
    row=add_task(store)
    worker=PersistentWorker(q,"worker-1",lambda task,lease:{"id":task["task_id"]})
    assert worker.run_once() is True
    assert worker.run_once() is False
    assert store.get_task_run(row["task_run_id"])["state"]=="succeeded"

def test_worker_queue_requires_file_database():
    with pytest.raises(ValueError): SQLiteWorkerQueue(SQLiteAgentStore(":memory:"))
