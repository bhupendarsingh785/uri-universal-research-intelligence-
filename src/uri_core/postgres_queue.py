"""PostgreSQL multi-host worker queue using row locks, leases and fencing."""
from __future__ import annotations
from datetime import datetime,timedelta,timezone
import json
import random
from typing import Any
from uuid import uuid4
from .worker_queue import LeaseLost,WorkerLease

_SAFE={"read","research"}
_TRANSIENT={"timeout","connection","rate_limit","temporarily_unavailable","worker_lost"}

class PostgresWorkerQueue:
    """Shared multi-host queue. PostgreSQL transactions are the ownership authority."""
    def __init__(self,dsn:str,*,connect_factory=None):
        if not isinstance(dsn,str) or not dsn.strip(): raise ValueError("dsn must be non-empty")
        self.dsn=dsn
        if connect_factory is None:
            try:
                import psycopg
                from psycopg.rows import dict_row
            except ImportError as exc:
                raise RuntimeError("install uri-core[postgres] to use PostgresWorkerQueue") from exc
            self._connect=lambda:psycopg.connect(self.dsn,row_factory=dict_row)
        else:
            if not callable(connect_factory): raise TypeError("connect_factory must be callable")
            self._connect=connect_factory

    @staticmethod
    def _worker_id(value:str)->str:
        if not isinstance(value,str) or not value.strip() or len(value)>200:
            raise ValueError("worker_id must be non-empty and at most 200 characters")
        return value.strip()

    @staticmethod
    def _event(cur,task_run_id:str,event_type:str,details:dict[str,Any])->None:
        cur.execute("""INSERT INTO uri_worker_events(task_run_id,event_type,details)
            VALUES(%s,%s,%s::jsonb)""",(task_run_id,event_type,json.dumps(details,allow_nan=False)))

    def migrate(self)->None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS uri_worker_tasks (
                        task_run_id TEXT PRIMARY KEY,
                        run_id TEXT NOT NULL,
                        task_id TEXT NOT NULL,
                        idempotency_key TEXT UNIQUE,
                        goal TEXT NOT NULL,
                        capability TEXT NOT NULL,
                        action_class TEXT NOT NULL,
                        dependencies JSONB NOT NULL DEFAULT '[]'::jsonb,
                        payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                        state TEXT NOT NULL CHECK(state IN
                          ('pending','running','succeeded','failed','blocked','cancelled','interrupted')),
                        attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count>=0),
                        max_attempts INTEGER NOT NULL CHECK(max_attempts BETWEEN 1 AND 20),
                        output_json JSONB,
                        error TEXT,
                        cancellation_requested BOOLEAN NOT NULL DEFAULT FALSE,
                        lease_owner TEXT,
                        lease_expires_at TIMESTAMPTZ,
                        heartbeat_at TIMESTAMPTZ,
                        fencing_token BIGINT NOT NULL DEFAULT 0 CHECK(fencing_token>=0),
                        next_attempt_at TIMESTAMPTZ,
                        last_error_class TEXT,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        started_at TIMESTAMPTZ,
                        finished_at TIMESTAMPTZ,
                        UNIQUE(run_id,task_id)
                    )
                """)
                cur.execute("""CREATE INDEX IF NOT EXISTS idx_uri_worker_queue
                    ON uri_worker_tasks(state,next_attempt_at,created_at)""")
                cur.execute("""CREATE INDEX IF NOT EXISTS idx_uri_worker_lease
                    ON uri_worker_tasks(state,lease_expires_at)""")
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS uri_worker_events (
                        event_id BIGSERIAL PRIMARY KEY,
                        task_run_id TEXT NOT NULL REFERENCES uri_worker_tasks(task_run_id) ON DELETE CASCADE,
                        event_type TEXT NOT NULL,
                        details JSONB NOT NULL DEFAULT '{}'::jsonb,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                """)
                cur.execute("""CREATE INDEX IF NOT EXISTS idx_uri_worker_events_task
                    ON uri_worker_events(task_run_id,event_id)""")

    def enqueue(self,*,run_id:str,task_id:str,goal:str,capability:str,action_class:str,
                dependencies:tuple[str,...]=(),payload:dict[str,Any]|None=None,
                idempotency_key:str|None=None,max_attempts:int=3)->dict[str,Any]:
        for name,value in (("run_id",run_id),("task_id",task_id),("goal",goal),
                           ("capability",capability),("action_class",action_class)):
            if not isinstance(value,str) or not value.strip() or len(value)>12000:
                raise ValueError(f"{name} must be a non-empty bounded string")
        if action_class not in {"read","research","create_artifact","modify_system","external_side_effect","destructive"}:
            raise ValueError("unsupported action_class")
        if not isinstance(dependencies,tuple) or any(not isinstance(x,str) or not x.strip() for x in dependencies):
            raise ValueError("dependencies must be a tuple of non-empty task IDs")
        if len(set(dependencies))!=len(dependencies): raise ValueError("dependencies must be unique")
        if payload is None: payload={}
        if not isinstance(payload,dict): raise TypeError("payload must be an object")
        if idempotency_key is not None and (not isinstance(idempotency_key,str) or not idempotency_key.strip()):
            raise ValueError("idempotency_key must be non-empty or None")
        if isinstance(max_attempts,bool) or not isinstance(max_attempts,int) or not 1<=max_attempts<=20:
            raise ValueError("max_attempts must be between 1 and 20")
        deps=json.dumps(list(dependencies),allow_nan=False)
        data=json.dumps(payload,ensure_ascii=False,allow_nan=False)
        if len(deps.encode())>65536 or len(data.encode())>1024*1024:
            raise ValueError("task dependencies/payload exceed configured size limit")
        task_run_id=str(uuid4())
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO uri_worker_tasks(task_run_id,run_id,task_id,idempotency_key,
                        goal,capability,action_class,dependencies,payload,state,max_attempts)
                    VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,'pending',%s)
                    ON CONFLICT DO NOTHING RETURNING *
                """,(task_run_id,run_id.strip(),task_id.strip(),idempotency_key,
                     goal.strip(),capability.strip(),action_class,deps,data,max_attempts))
                row=cur.fetchone()
                if row is not None:
                    self._event(cur,task_run_id,"enqueued",{"run_id":run_id,"task_id":task_id})
                    return dict(row)
                if idempotency_key is not None:
                    cur.execute("SELECT * FROM uri_worker_tasks WHERE idempotency_key=%s",(idempotency_key,))
                else:
                    cur.execute("SELECT * FROM uri_worker_tasks WHERE run_id=%s AND task_id=%s",
                                (run_id.strip(),task_id.strip()))
                old=cur.fetchone()
                if old is None: raise ValueError("task ID or idempotency key conflicts with another task")
                same=(old["run_id"]==run_id.strip() and old["task_id"]==task_id.strip()
                      and old["goal"]==goal.strip() and old["capability"]==capability.strip()
                      and old["action_class"]==action_class and old["dependencies"]==list(dependencies)
                      and old["payload"]==payload and old["max_attempts"]==max_attempts)
                if not same: raise ValueError("idempotency key or task ID reused for a different request")
                return dict(old)

    def get(self,task_run_id:str)->dict[str,Any]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM uri_worker_tasks WHERE task_run_id=%s",(task_run_id,))
                row=cur.fetchone()
        if row is None: raise KeyError(task_run_id)
        return dict(row)

    def claim(self,worker_id:str,*,lease_seconds:float=30)->WorkerLease|None:
        worker_id=self._worker_id(worker_id)
        if isinstance(lease_seconds,bool) or not isinstance(lease_seconds,(int,float)) or not 1<=lease_seconds<=3600:
            raise ValueError("lease_seconds must be between 1 and 3600")
        now=datetime.now(timezone.utc); expires=now+timedelta(seconds=lease_seconds)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT * FROM uri_worker_tasks
                    WHERE state='pending' AND cancellation_requested=FALSE
                      AND action_class IN ('read','research')
                      AND (next_attempt_at IS NULL OR next_attempt_at<=NOW())
                    ORDER BY created_at,task_run_id
                    LIMIT 100 FOR UPDATE SKIP LOCKED
                """)
                candidates=cur.fetchall()
                row=None
                for candidate in candidates:
                    ready=True
                    for dep in candidate["dependencies"]:
                        cur.execute("SELECT state FROM uri_worker_tasks WHERE run_id=%s AND task_id=%s",
                                    (candidate["run_id"],dep))
                        parent=cur.fetchone()
                        if parent is None or parent["state"]!="succeeded":
                            ready=False
                            break
                    if ready:
                        row=candidate
                        break
                if row is None: return None
                token=int(row["fencing_token"])+1
                cur.execute("""
                    UPDATE uri_worker_tasks SET state='running',attempt_count=attempt_count+1,
                        lease_owner=%s,lease_expires_at=%s,heartbeat_at=%s,fencing_token=%s,
                        started_at=COALESCE(started_at,NOW()),updated_at=NOW(),
                        next_attempt_at=NULL,error=NULL
                    WHERE task_run_id=%s AND state='pending' RETURNING *
                """,(worker_id,expires,now,token,row["task_run_id"]))
                updated=cur.fetchone()
                self._event(cur,row["task_run_id"],"claimed",
                            {"worker_id":worker_id,"fencing_token":token})
        task=dict(updated)
        return WorkerLease(task["task_run_id"],task["run_id"],task["task_id"],worker_id,
                           token,task["lease_expires_at"].isoformat(),task["attempt_count"],task)

    def heartbeat(self,lease:WorkerLease,*,lease_seconds:float=30)->str:
        if isinstance(lease_seconds,bool) or not isinstance(lease_seconds,(int,float)) or not 1<=lease_seconds<=3600:
            raise ValueError("lease_seconds must be between 1 and 3600")
        now=datetime.now(timezone.utc); expires=now+timedelta(seconds=lease_seconds)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("""UPDATE uri_worker_tasks SET heartbeat_at=%s,lease_expires_at=%s,updated_at=NOW()
                    WHERE task_run_id=%s AND state='running' AND lease_owner=%s AND fencing_token=%s
                      AND lease_expires_at>NOW()""",
                    (now,expires,lease.task_run_id,lease.worker_id,lease.fencing_token))
                if cur.rowcount!=1: raise LeaseLost("heartbeat rejected: expired or stale fencing token")
                self._event(cur,lease.task_run_id,"heartbeat",
                            {"worker_id":lease.worker_id,"fencing_token":lease.fencing_token})
        return expires.isoformat()

    def complete(self,lease:WorkerLease,output:Any)->dict[str,Any]:
        data=json.dumps(output,ensure_ascii=False,allow_nan=False)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("""UPDATE uri_worker_tasks SET state='succeeded',output_json=%s::jsonb,
                    error=NULL,finished_at=NOW(),updated_at=NOW(),lease_owner=NULL,
                    lease_expires_at=NULL,heartbeat_at=NULL
                    WHERE task_run_id=%s AND state='running' AND lease_owner=%s
                      AND fencing_token=%s AND lease_expires_at>NOW()
                      AND cancellation_requested=FALSE RETURNING *""",
                    (data,lease.task_run_id,lease.worker_id,lease.fencing_token))
                row=cur.fetchone()
                if row is None: raise LeaseLost("completion rejected: expired, cancelled or stale lease")
                self._event(cur,lease.task_run_id,"succeeded",
                            {"worker_id":lease.worker_id,"fencing_token":lease.fencing_token})
        return dict(row)

    def fail(self,lease:WorkerLease,*,error:str,error_class:str,retry_base_seconds:float=1,
             retry_max_seconds:float=60,jitter:bool=True)->dict[str,Any]:
        if not isinstance(error,str) or len(error)>12000: raise ValueError("error must be a string of at most 12000 characters")
        if not isinstance(error_class,str) or not error_class.strip() or len(error_class)>100:
            raise ValueError("error_class must be non-empty and at most 100 characters")
        if isinstance(retry_base_seconds,bool) or not isinstance(retry_base_seconds,(int,float)) or retry_base_seconds<0:
            raise ValueError("retry_base_seconds must be non-negative")
        if isinstance(retry_max_seconds,bool) or not isinstance(retry_max_seconds,(int,float)) or retry_max_seconds<retry_base_seconds:
            raise ValueError("retry_max_seconds must be >= retry_base_seconds")
        now=datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM uri_worker_tasks WHERE task_run_id=%s FOR UPDATE",
                            (lease.task_run_id,))
                row=cur.fetchone()
                if row is None: raise KeyError(lease.task_run_id)
                if (row["state"]!="running" or row["lease_owner"]!=lease.worker_id
                    or row["fencing_token"]!=lease.fencing_token or row["lease_expires_at"] is None
                    or row["lease_expires_at"]<=now):
                    raise LeaseLost("failure report rejected: expired or stale lease")
                retry=(error_class in _TRANSIENT and row["action_class"] in _SAFE
                       and row["attempt_count"]<row["max_attempts"] and not row["cancellation_requested"])
                if retry:
                    delay=min(float(retry_max_seconds),float(retry_base_seconds)*2**max(0,row["attempt_count"]-1))
                    if jitter and delay: delay=random.uniform(delay*.5,delay)
                    state="pending"; next_at=now+timedelta(seconds=delay); finished=None
                else:
                    state="cancelled" if row["cancellation_requested"] else "failed"
                    next_at=None; finished=now
                cur.execute("""UPDATE uri_worker_tasks SET state=%s,error=%s,last_error_class=%s,
                    next_attempt_at=%s,finished_at=%s,updated_at=NOW(),lease_owner=NULL,
                    lease_expires_at=NULL,heartbeat_at=NULL WHERE task_run_id=%s RETURNING *""",
                    (state,error,error_class,next_at,finished,lease.task_run_id))
                updated=cur.fetchone()
                self._event(cur,lease.task_run_id,"retry_scheduled" if retry else state,
                            {"error_class":error_class,"attempt":row["attempt_count"],"next_attempt_at":str(next_at)})
        return dict(updated)

    def reconcile_dependencies(self,*,run_id:str|None=None,limit:int=1000)->int:
        if isinstance(limit,bool) or not isinstance(limit,int) or not 1<=limit<=1000:
            raise ValueError("limit must be between 1 and 1000")
        if run_id is not None and (not isinstance(run_id,str) or not run_id.strip()):
            raise ValueError("run_id must be non-empty or None")
        blocked=0
        with self._connect() as conn:
            with conn.cursor() as cur:
                if run_id is None:
                    cur.execute("""SELECT * FROM uri_worker_tasks WHERE state='pending'
                        ORDER BY created_at LIMIT %s FOR UPDATE SKIP LOCKED""",(limit,))
                else:
                    cur.execute("""SELECT * FROM uri_worker_tasks WHERE state='pending' AND run_id=%s
                        ORDER BY created_at LIMIT %s FOR UPDATE SKIP LOCKED""",(run_id,limit))
                for row in cur.fetchall():
                    failed=[]
                    for dep in row["dependencies"]:
                        cur.execute("SELECT state FROM uri_worker_tasks WHERE run_id=%s AND task_id=%s",
                                    (row["run_id"],dep))
                        parent=cur.fetchone()
                        if parent and parent["state"] in {"failed","blocked","cancelled","interrupted"}:
                            failed.append(dep)
                    if failed:
                        cur.execute("""UPDATE uri_worker_tasks SET state='blocked',error=%s,
                            finished_at=NOW(),updated_at=NOW() WHERE task_run_id=%s AND state='pending'""",
                            ("dependency failed: "+", ".join(failed),row["task_run_id"]))
                        self._event(cur,row["task_run_id"],"blocked",{"failed_dependencies":failed})
                        blocked+=1
        return blocked

    def reap_expired(self,*,run_id:str|None=None,limit:int=1000)->int:
        if isinstance(limit,bool) or not isinstance(limit,int) or not 1<=limit<=1000:
            raise ValueError("limit must be between 1 and 1000")
        if run_id is not None and (not isinstance(run_id,str) or not run_id.strip()):
            raise ValueError("run_id must be non-empty or None")
        count=0; now=datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                if run_id is None:
                    cur.execute("""SELECT * FROM uri_worker_tasks WHERE state='running'
                        AND lease_expires_at<=NOW() ORDER BY lease_expires_at
                        LIMIT %s FOR UPDATE SKIP LOCKED""",(limit,))
                else:
                    cur.execute("""SELECT * FROM uri_worker_tasks WHERE state='running' AND run_id=%s
                        AND lease_expires_at<=NOW() ORDER BY lease_expires_at
                        LIMIT %s FOR UPDATE SKIP LOCKED""",(run_id,limit))
                for row in cur.fetchall():
                    safe=(not row["cancellation_requested"] and row["action_class"] in _SAFE
                          and row["attempt_count"]<row["max_attempts"])
                    state=("cancelled" if row["cancellation_requested"] else
                           "pending" if safe else "interrupted")
                    cur.execute("""UPDATE uri_worker_tasks SET state=%s,error=%s,
                        last_error_class='worker_lost',next_attempt_at=%s,
                        lease_owner=NULL,lease_expires_at=NULL,heartbeat_at=NULL,
                        finished_at=CASE WHEN %s IN ('interrupted','cancelled') THEN NOW() ELSE finished_at END,
                        updated_at=NOW() WHERE task_run_id=%s""",
                        (state,"worker lease expired; safe retry" if safe else
                         "worker lease expired; reconciliation required",now if safe else None,
                         state,row["task_run_id"]))
                    self._event(cur,row["task_run_id"],"lease_expired",{"requeued":safe})
                    count+=1
        return count


    def summarize_run(self,run_id:str)->dict[str,Any]:
        if not isinstance(run_id,str) or not run_id.strip():
            raise ValueError("run_id must be non-empty")
        states=("pending","running","succeeded","failed","blocked","cancelled","interrupted")
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("""SELECT state,COUNT(*) AS count FROM uri_worker_tasks
                    WHERE run_id=%s GROUP BY state""",(run_id.strip(),))
                rows=cur.fetchall()
        if not rows: raise KeyError(f"unknown run: {run_id}")
        counts={state:0 for state in states}
        for row in rows:
            if row["state"] in counts: counts[row["state"]]=int(row["count"])
        total=sum(counts.values())
        if counts["running"]: state="running"
        elif counts["pending"]: state="pending"
        elif counts["interrupted"]: state="interrupted"
        elif counts["failed"] or counts["blocked"]: state="failed"
        elif counts["cancelled"]: state="cancelled"
        elif counts["succeeded"]==total: state="succeeded"
        else: state="unknown"
        return {"run_id":run_id.strip(),"state":state,"total_tasks":total,"state_counts":counts}

    def recover_run(self,run_id:str)->dict[str,Any]:
        """Reap safe expired tasks and reconcile descendants for one durable DAG run."""
        if not isinstance(run_id,str) or not run_id.strip():
            raise ValueError("run_id must be non-empty")
        reaped=self.reap_expired(run_id=run_id.strip())
        blocked=self.reconcile_dependencies(run_id=run_id.strip())
        summary=self.summarize_run(run_id)
        return {**summary,"reaped_leases":reaped,"blocked_descendants":blocked}
