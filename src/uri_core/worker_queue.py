"""SQLite worker queue with atomic leases, fencing, bounded retries and polling."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import random
import threading
from typing import Any, Callable
from .agent_store import SQLiteAgentStore

_SAFE = frozenset({"read", "research"})
_TRANSIENT = frozenset({"timeout", "connection", "rate_limit", "temporarily_unavailable", "worker_lost"})

def _now() -> datetime:
    return datetime.now(timezone.utc)

def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

@dataclass(frozen=True, slots=True)
class WorkerLease:
    task_run_id: str
    run_id: str
    task_id: str | None
    worker_id: str
    fencing_token: int
    lease_expires_at: str
    attempt_count: int
    task: dict[str, Any]

class LeaseLost(RuntimeError):
    """A worker attempted to use a stale or expired lease."""

class SQLiteWorkerQueue:
    """Process-shared queue for workers on one host using a local SQLite file.

    Multi-host production deployments must use a server database/broker with
    tested row-lock semantics; SQLite on network filesystems is not supported.
    """
    def __init__(self, store: SQLiteAgentStore) -> None:
        if not isinstance(store, SQLiteAgentStore):
            raise TypeError("store must be an SQLiteAgentStore")
        if store._memory:
            raise ValueError("worker queue requires file-backed SQLite")
        self.store = store

    @staticmethod
    def _worker_id(value: str) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise ValueError("worker_id must be a non-empty string of at most 200 characters")
        return value.strip()

    def claim(self, worker_id: str, *, lease_seconds: float = 30) -> WorkerLease | None:
        worker_id = self._worker_id(worker_id)
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, (int,float)) or not 1 <= lease_seconds <= 3600:
            raise ValueError("lease_seconds must be between 1 and 3600")
        now = _now()
        now_text = _iso(now)
        expires = _iso(now + timedelta(seconds=lease_seconds))
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            candidates = db.execute("""
                SELECT * FROM agent_task_runs
                WHERE state='pending' AND cancellation_requested=0
                  AND action_class IN ('read','research')
                  AND (next_attempt_at IS NULL OR julianday(next_attempt_at)<=julianday(?))
                ORDER BY created_at,task_run_id LIMIT 100
            """, (now_text,)).fetchall()
            row = None
            for candidate in candidates:
                ready = True
                for dep in json.loads(candidate["dependencies_json"]):
                    parent = db.execute(
                        "SELECT state FROM agent_task_runs WHERE run_id=? AND task_id=?",
                        (candidate["run_id"], dep),
                    ).fetchone()
                    if parent is None or parent["state"] != "succeeded":
                        ready = False
                        break
                if ready:
                    row = candidate
                    break
            if row is None:
                return None
            token = int(row["fencing_token"]) + 1
            cur = db.execute("""
                UPDATE agent_task_runs SET state='running',attempt_count=attempt_count+1,
                    lease_owner=?,lease_expires_at=?,heartbeat_at=?,fencing_token=?,
                    started_at=COALESCE(started_at,?),updated_at=?,next_attempt_at=NULL,error=NULL
                WHERE task_run_id=? AND state='pending' AND fencing_token=?
            """, (worker_id,expires,now_text,token,now_text,now_text,row["task_run_id"],row["fencing_token"]))
            if cur.rowcount != 1:
                return None
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES('task_lease_claimed',?,?,?)""",
                (row["agent_id"],row["goal"],json.dumps({
                    "task_run_id":row["task_run_id"],"worker_id":worker_id,"fencing_token":token,
                })))
            updated = db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?",
                                 (row["task_run_id"],)).fetchone()
        task = self.store._task_run_dict(updated)
        return WorkerLease(task["task_run_id"],task["run_id"],task["task_id"],
                           worker_id,token,expires,task["attempt_count"],task)

    def heartbeat(self, lease: WorkerLease, *, lease_seconds: float = 30) -> str:
        if not isinstance(lease, WorkerLease):
            raise TypeError("lease must be a WorkerLease")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds,(int,float)) or not 1 <= lease_seconds <= 3600:
            raise ValueError("lease_seconds must be between 1 and 3600")
        now = _now()
        now_text = _iso(now)
        expires = _iso(now + timedelta(seconds=lease_seconds))
        with self.store._connect() as db:
            cur = db.execute("""
                UPDATE agent_task_runs SET heartbeat_at=?,lease_expires_at=?,updated_at=?
                WHERE task_run_id=? AND state='running' AND lease_owner=? AND fencing_token=?
                  AND julianday(lease_expires_at)>julianday(?)
            """,(now_text,expires,now_text,lease.task_run_id,lease.worker_id,lease.fencing_token,now_text))
            if cur.rowcount != 1:
                raise LeaseLost("heartbeat rejected: lease expired or fencing token stale")
        return expires

    def complete(self, lease: WorkerLease, output: Any) -> dict[str, Any]:
        encoded = self.store._task_json(output,"output")
        now = _iso(_now())
        with self.store._connect() as db:
            cur = db.execute("""
                UPDATE agent_task_runs SET state='succeeded',output_json=?,error=NULL,
                    finished_at=?,updated_at=?,lease_owner=NULL,lease_expires_at=NULL,heartbeat_at=NULL
                WHERE task_run_id=? AND state='running' AND lease_owner=? AND fencing_token=?
                  AND julianday(lease_expires_at)>julianday(?) AND cancellation_requested=0
            """,(encoded,now,now,lease.task_run_id,lease.worker_id,lease.fencing_token,now))
            if cur.rowcount != 1:
                raise LeaseLost("completion rejected: expired, cancelled or stale lease")
            row = db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?",
                             (lease.task_run_id,)).fetchone()
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES('task_run_succeeded',?,?,?)""",
                (row["agent_id"],row["goal"],json.dumps({
                    "task_run_id":lease.task_run_id,"worker_id":lease.worker_id,
                    "fencing_token":lease.fencing_token,
                })))
        return self.store._task_run_dict(row)

    def fail(self, lease: WorkerLease, *, error: str, error_class: str,
             retry_base_seconds: float = 1, retry_max_seconds: float = 60,
             jitter: bool = True) -> dict[str, Any]:
        if not isinstance(error,str) or len(error)>12000:
            raise ValueError("error must be a string of at most 12000 characters")
        if not isinstance(error_class,str) or not error_class.strip() or len(error_class)>100:
            raise ValueError("error_class must be non-empty and at most 100 characters")
        if isinstance(retry_base_seconds,bool) or not isinstance(retry_base_seconds,(int,float)) or retry_base_seconds<0:
            raise ValueError("retry_base_seconds must be non-negative")
        if isinstance(retry_max_seconds,bool) or not isinstance(retry_max_seconds,(int,float)) or retry_max_seconds<retry_base_seconds:
            raise ValueError("retry_max_seconds must be >= retry_base_seconds")
        now = _now()
        now_text = _iso(now)
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?",
                             (lease.task_run_id,)).fetchone()
            if row is None:
                raise KeyError(lease.task_run_id)
            if (row["state"]!="running" or row["lease_owner"]!=lease.worker_id
                or row["fencing_token"]!=lease.fencing_token or row["lease_expires_at"] is None
                or datetime.fromisoformat(row["lease_expires_at"])<=now):
                raise LeaseLost("failure report rejected: stale or expired lease")
            retry = (error_class in _TRANSIENT and row["action_class"] in _SAFE
                     and row["attempt_count"]<row["max_attempts"]
                     and not row["cancellation_requested"])
            if retry:
                delay=min(float(retry_max_seconds),float(retry_base_seconds)*2**max(0,row["attempt_count"]-1))
                if jitter and delay:
                    delay=random.uniform(delay*0.5,delay)
                next_at=_iso(now+timedelta(seconds=delay))
                state="pending"
            else:
                next_at=None
                state="cancelled" if row["cancellation_requested"] else "failed"
            db.execute("""
                UPDATE agent_task_runs SET state=?,error=?,last_error_class=?,next_attempt_at=?,
                    finished_at=?,updated_at=?,lease_owner=NULL,lease_expires_at=NULL,heartbeat_at=NULL
                WHERE task_run_id=? AND state='running' AND lease_owner=? AND fencing_token=?
            """,(state,error,error_class,next_at,None if retry else now_text,now_text,
                 lease.task_run_id,lease.worker_id,lease.fencing_token))
            db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                VALUES(?,?,?,?)""",
                ("task_retry_scheduled" if retry else "task_run_"+state,row["agent_id"],row["goal"],
                 json.dumps({"task_run_id":lease.task_run_id,"error_class":error_class,
                             "next_attempt_at":next_at,"attempt":row["attempt_count"]})))
            updated=db.execute("SELECT * FROM agent_task_runs WHERE task_run_id=?",
                               (lease.task_run_id,)).fetchone()
        return self.store._task_run_dict(updated)

    def reconcile_dependencies(self, *, limit: int = 1000) -> int:
        if isinstance(limit,bool) or not isinstance(limit,int) or not 1<=limit<=1000:
            raise ValueError("limit must be between 1 and 1000")
        blocked=0
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows=db.execute("""SELECT * FROM agent_task_runs WHERE state='pending'
                AND cancellation_requested=0 ORDER BY created_at,task_run_id LIMIT ?""",(limit,)).fetchall()
            for row in rows:
                failed=[]
                for dep in json.loads(row["dependencies_json"]):
                    parent=db.execute("SELECT state FROM agent_task_runs WHERE run_id=? AND task_id=?",
                                      (row["run_id"],dep)).fetchone()
                    if parent is not None and parent["state"] in {"failed","blocked","cancelled","interrupted"}:
                        failed.append(dep)
                if failed:
                    now=_iso(_now())
                    db.execute("""UPDATE agent_task_runs SET state='blocked',error=?,finished_at=?,updated_at=?
                        WHERE task_run_id=? AND state='pending'""",
                        ("dependency failed: "+", ".join(failed),now,now,row["task_run_id"]))
                    db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                        VALUES('task_run_blocked',?,?,?)""",
                        (row["agent_id"],row["goal"],json.dumps({
                            "task_run_id":row["task_run_id"],"failed_dependencies":failed})))
                    blocked+=1
        return blocked

    def reap_expired(self) -> int:
        now=_iso(_now())
        count=0
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows=db.execute("""SELECT * FROM agent_task_runs WHERE state='running'
                AND lease_expires_at IS NOT NULL AND julianday(lease_expires_at)<=julianday(?)""",
                (now,)).fetchall()
            for row in rows:
                safe=row["action_class"] in _SAFE and row["attempt_count"]<row["max_attempts"]
                state="pending" if safe else "interrupted"
                db.execute("""UPDATE agent_task_runs SET state=?,error=?,last_error_class='worker_lost',
                    next_attempt_at=?,lease_owner=NULL,lease_expires_at=NULL,heartbeat_at=NULL,
                    updated_at=?,finished_at=CASE WHEN ?='interrupted' THEN ? ELSE finished_at END
                    WHERE task_run_id=? AND state='running'""",
                    (state,"worker lease expired; safe retry scheduled" if safe else
                     "worker lease expired; explicit reconciliation required",now if safe else None,
                     now,state,now,row["task_run_id"]))
                db.execute("""INSERT INTO agent_events(event_type,agent_id,task_goal,details_json)
                    VALUES('task_lease_expired',?,?,?)""",
                    (row["agent_id"],row["goal"],json.dumps({
                        "task_run_id":row["task_run_id"],"requeued":safe})))
                count+=1
        return count

class LeaseContext:
    """Heartbeat helper; long-running handlers should call raise_if_lost()."""
    def __init__(self,queue:SQLiteWorkerQueue,lease:WorkerLease,lease_seconds:float) -> None:
        self.queue=queue; self.lease=lease; self.lease_seconds=lease_seconds
        self._lost=threading.Event(); self._stop=threading.Event()
        self._thread=threading.Thread(target=self._loop,daemon=True); self._thread.start()
    def _loop(self) -> None:
        while not self._stop.wait(max(0.25,self.lease_seconds/3)):
            try: self.queue.heartbeat(self.lease,lease_seconds=self.lease_seconds)
            except Exception: self._lost.set(); return
    def raise_if_lost(self) -> None:
        if self._lost.is_set(): raise LeaseLost("worker lease lost; stop before committing side effects")
    def close(self) -> None:
        self._stop.set(); self._thread.join(timeout=2)

class PersistentWorker:
    """Persistent polling loop for one worker process."""
    def __init__(self,queue:SQLiteWorkerQueue,worker_id:str,
                 handler:Callable[[dict[str,Any],LeaseContext],Any],*,
                 lease_seconds:float=30,idle_seconds:float=0.5) -> None:
        self.queue=queue; self.worker_id=queue._worker_id(worker_id)
        if not callable(handler): raise TypeError("handler must be callable")
        if isinstance(lease_seconds,bool) or not isinstance(lease_seconds,(int,float)) or not 1<=lease_seconds<=3600:
            raise ValueError("lease_seconds must be between 1 and 3600")
        if isinstance(idle_seconds,bool) or not isinstance(idle_seconds,(int,float)) or not 0.01<=idle_seconds<=60:
            raise ValueError("idle_seconds must be between 0.01 and 60")
        self.handler=handler; self.lease_seconds=float(lease_seconds); self.idle_seconds=float(idle_seconds)
    def run_once(self) -> bool:
        # Each polling cycle performs bounded recovery before taking new work.
        self.queue.reap_expired()
        self.queue.reconcile_dependencies()
        lease=self.queue.claim(self.worker_id,lease_seconds=self.lease_seconds)
        if lease is None: return False
        context=LeaseContext(self.queue,lease,self.lease_seconds)
        try:
            output=self.handler(lease.task,context); context.raise_if_lost()
            self.queue.complete(lease,output)
        except LeaseLost:
            pass
        except TimeoutError as exc:
            try: self.queue.fail(lease,error=str(exc)[:12000] or "timeout",error_class="timeout")
            except LeaseLost: pass
        except ConnectionError as exc:
            try: self.queue.fail(lease,error=str(exc)[:12000] or "connection failure",error_class="connection")
            except LeaseLost: pass
        except Exception as exc:
            try: self.queue.fail(lease,error=f"{type(exc).__name__}: {exc}"[:12000],error_class="permanent")
            except LeaseLost: pass
        finally: context.close()
        return True
    def run_forever(self,stop_event:threading.Event) -> None:
        if not isinstance(stop_event,threading.Event): raise TypeError("stop_event must be a threading.Event")
        while not stop_event.is_set():
            if not self.run_once(): stop_event.wait(self.idle_seconds)
