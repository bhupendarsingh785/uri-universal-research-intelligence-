"""Production readiness acceptance checks; this module never deploys or merges."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import os
import sqlite3
from typing import Any,Callable
from uuid import uuid4
from .agent_store import SQLiteAgentStore
from .head_runtime import HeadAgentRuntime
from .model_router import ModelRouter
from .openai_adapter import OpenAIResponsesClient
from .worker_queue import SQLiteWorkerQueue

@dataclass(frozen=True,slots=True)
class AcceptanceCheck:
    name:str
    status:str
    summary:str

@dataclass(frozen=True,slots=True)
class AcceptanceReport:
    checks:tuple[AcceptanceCheck,...]
    backup_path:str|None
    @property
    def release_eligible(self)->bool:
        return bool(self.checks) and all(item.status=="passed" for item in self.checks)
    @property
    def failed(self)->tuple[AcceptanceCheck,...]:
        return tuple(item for item in self.checks if item.status=="failed")
    @property
    def skipped(self)->tuple[AcceptanceCheck,...]:
        return tuple(item for item in self.checks if item.status=="skipped")

class ProductionAcceptance:
    """Run isolated backup/restore and worker-queue smoke checks before release.

    Live model and sandbox probes are mandatory for release eligibility. If not
    supplied, they are marked skipped and release_eligible remains false.
    """
    def __init__(self,runtime:HeadAgentRuntime,*,evidence_database:str|Path):
        if not isinstance(runtime,HeadAgentRuntime): raise TypeError("runtime must be HeadAgentRuntime")
        if not isinstance(evidence_database,(str,Path)) or not str(evidence_database).strip():
            raise ValueError("evidence_database must be a non-empty path")
        self.runtime=runtime; self.evidence_database=Path(evidence_database)

    @staticmethod
    def _probe(name:str,callback:Callable[[],Any]|None)->AcceptanceCheck:
        if callback is None: return AcceptanceCheck(name,"skipped","probe not configured")
        try:
            result=callback()
            if result is True: return AcceptanceCheck(name,"passed","probe passed")
            return AcceptanceCheck(name,"failed","probe did not return exactly true")
        except Exception as exc:
            return AcceptanceCheck(name,"failed",f"probe raised {type(exc).__name__}")

    def run(self,*,output_directory:str|Path,
            live_model_probe:Callable[[],bool]|None=None,
            sandbox_probe:Callable[[],bool]|None=None)->AcceptanceReport:
        checks=[]; backup_path=None
        health=self.runtime.health.run()
        checks.append(AcceptanceCheck("runtime_health",
            "passed" if health.status.value=="healthy" else "failed",
            "registered health probes healthy" if health.status.value=="healthy" else "registered health probes not healthy"))
        integrity=self.runtime.store.verify_integrity()
        checks.append(AcceptanceCheck("agent_store_integrity","passed" if integrity else "failed",
                                      "SQLite integrity_check result"))
        out=Path(output_directory); out.mkdir(parents=True,exist_ok=True)
        backup=out/("uri-acceptance-"+uuid4().hex+".sqlite")
        try:
            self.runtime.store.backup_to(backup)
            restored=SQLiteAgentStore(backup)
            restore_ok=restored.verify_integrity()
            checks.append(AcceptanceCheck("agent_backup_restore","passed" if restore_ok else "failed",
                                          "backup restored and integrity verified"))
            if restore_ok:
                queue=SQLiteWorkerQueue(restored)
                task=restored.create_task_run(
                    run_id="acceptance-"+uuid4().hex,task_id="worker-smoke",
                    goal="production acceptance worker smoke",capability="acceptance",
                    action_class="research",max_attempts=1)
                lease=queue.claim("acceptance-worker",lease_seconds=30)
                if lease is None or lease.task_run_id!=task["task_run_id"]:
                    raise RuntimeError("worker queue failed to claim acceptance task")
                queue.heartbeat(lease,lease_seconds=30)
                finished=queue.complete(lease,{"acceptance":"passed"})
                checks.append(AcceptanceCheck("worker_lease_fencing","passed" if finished["state"]=="succeeded" else "failed",
                                              "isolated claim, heartbeat, fencing and completion passed"))
            backup_path=str(backup)
        except Exception as exc:
            checks.append(AcceptanceCheck("agent_backup_restore","failed",f"backup/restore failed: {type(exc).__name__}"))
        try:
            db=sqlite3.connect(f"file:{self.evidence_database.resolve()}?mode=ro",uri=True,timeout=10)
            try: row=db.execute("PRAGMA integrity_check").fetchone()
            finally: db.close()
            evidence_ok=bool(row and row[0]=="ok")
            checks.append(AcceptanceCheck("evidence_store_integrity","passed" if evidence_ok else "failed",
                                          "SQLite evidence store integrity_check"))
        except Exception as exc:
            checks.append(AcceptanceCheck("evidence_store_integrity","failed",
                                          f"evidence store check failed: {type(exc).__name__}"))
        model=self.runtime.model_client
        if isinstance(model,OpenAIResponsesClient):
            model_ready=bool(model.model and os.environ.get(model.api_key_env))
        elif isinstance(model,ModelRouter):
            model_ready=bool(model.routes) and any(not x["circuit_open"] for x in model.health().values())
        else:
            model_ready=callable(model)
        checks.append(AcceptanceCheck("model_route_configuration","passed" if model_ready else "failed",
                                      "configured model route/credential presence; no live inference performed"))
        checks.append(self._probe("live_model_inference",live_model_probe))
        checks.append(self._probe("sandbox_runtime",sandbox_probe))
        return AcceptanceReport(tuple(checks),backup_path)
