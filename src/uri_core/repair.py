"""Approval-gated self-repair validation with checkpoints and rollback hooks."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import shutil
import re
from typing import Any, Callable, Sequence
from uuid import uuid4
from .sandbox import DockerSandboxRunner, SandboxResult

@dataclass(frozen=True, slots=True)
class RepairResult:
    candidate_id: str
    state: str
    checkpoint_path: str
    artifact_path: str | None
    test_results: tuple[dict[str,Any],...]
    error: str | None = None

class SelfRepairPipeline:
    """Validate a candidate in a digest-pinned sandbox before gated promotion.

    The pipeline never edits the original workspace or auto-merges/deploys.
    Deployment/promotion and rollback are injected callbacks owned by the host.
    """
    def __init__(self, sandbox: DockerSandboxRunner, *,
                 approval: Callable[[str,str,tuple[dict[str,Any],...]],bool],
                 promote: Callable[[str,str,str],Any],
                 rollback: Callable[[str,str,str],Any] | None = None,
                 max_workspace_bytes:int=250*1024*1024):
        if not isinstance(sandbox,DockerSandboxRunner): raise TypeError("sandbox must be DockerSandboxRunner")
        if not callable(approval) or not callable(promote): raise TypeError("approval and promote must be callable")
        if rollback is not None and not callable(rollback): raise TypeError("rollback must be callable or None")
        if isinstance(max_workspace_bytes,bool) or not isinstance(max_workspace_bytes,int) or not 1<=max_workspace_bytes<=2*1024*1024*1024:
            raise ValueError("max_workspace_bytes must be between 1 byte and 2 GiB")
        self.sandbox=sandbox; self.approval=approval; self.promote=promote
        self.rollback=rollback; self.max_workspace_bytes=max_workspace_bytes

    def _manifest(self,workspace:Path)->dict[str,str]:
        manifest={}; total=0
        for path in sorted(workspace.rglob("*")):
            if path.is_symlink(): raise ValueError("repair workspace must not contain symlinks")
            if path.is_file():
                total+=path.stat().st_size
                if total>self.max_workspace_bytes: raise ValueError("repair workspace exceeds configured size")
                hasher=hashlib.sha256()
                with path.open("rb") as stream:
                    for chunk in iter(lambda:stream.read(1024*1024),b""):
                        hasher.update(chunk)
                manifest[path.relative_to(workspace).as_posix()]=hasher.hexdigest()
        return manifest

    def run(self,*,candidate_id:str,base_workspace:str|Path,candidate_workspace:str|Path,
            checkpoint_root:str|Path,commands:Sequence[Sequence[str]])->RepairResult:
        if not isinstance(candidate_id,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}",candidate_id):
            raise ValueError("candidate_id must use 1-200 safe filename characters")
        if not isinstance(commands,(list,tuple)) or not commands or len(commands)>20:
            raise ValueError("commands must contain between 1 and 20 test commands")
        normalized=[]
        for command in commands:
            if not isinstance(command,(list,tuple)) or not command or len(command)>100:
                raise ValueError("each command must be a non-empty argument list")
            if any(not isinstance(arg,str) or not arg or "\x00" in arg for arg in command):
                raise ValueError("command arguments must be non-empty strings without NUL")
            normalized.append(tuple(command))
        base=Path(base_workspace).resolve(strict=True)
        candidate=Path(candidate_workspace).resolve(strict=True)
        if not base.is_dir() or not candidate.is_dir(): raise ValueError("base and candidate workspaces must be directories")
        base_manifest=self._manifest(base)
        candidate_manifest=self._manifest(candidate)
        root=Path(checkpoint_root)
        root.mkdir(parents=True,exist_ok=True)
        checkpoint=root/(candidate_id+"-"+uuid4().hex[:8])
        checkpoint.mkdir()
        shutil.copytree(base,checkpoint/"workspace",dirs_exist_ok=True,symlinks=False)
        (checkpoint/"manifest.json").write_text(json.dumps({
            "candidate_id":candidate_id,"base_manifest":base_manifest,
            "candidate_manifest":candidate_manifest,
        },sort_keys=True,indent=2),encoding="utf-8")
        test_results=[]; current:SandboxResult|None=None
        try:
            source=candidate
            for index,command in enumerate(normalized):
                previous=current
                current=self.sandbox.run(source,command)
                if previous is not None:
                    self.sandbox.discard(previous)
                test_results.append({
                    "index":index,"command":list(command),"exit_code":current.exit_code,
                    "timed_out":current.timed_out,"output_truncated":current.output_truncated,
                    "stdout":current.stdout[-8000:],"stderr":current.stderr[-8000:],
                    "success":current.success,
                })
                if not current.success:
                    self.sandbox.discard(current); current=None
                    return RepairResult(candidate_id,"validation_failed",str(checkpoint),None,
                                        tuple(test_results),"sandbox validation command failed")
                source=current.workspace
            if current is None: raise RuntimeError("sandbox did not produce a validated workspace")
            if self.approval(candidate_id,str(checkpoint),tuple(test_results)) is not True:
                self.sandbox.discard(current); current=None
                return RepairResult(candidate_id,"approval_denied",str(checkpoint),None,
                                    tuple(test_results),"explicit promotion approval was not granted")
            sandbox_artifact=str(current.workspace)
            artifact=None
            try:
                promoted=self.promote(candidate_id,sandbox_artifact,str(checkpoint))
                if promoted is not True and not isinstance(promoted,(str,Path)):
                    raise RuntimeError("promotion callback must return exactly true or an artifact path")
                artifact=str(promoted) if isinstance(promoted,(str,Path)) else None
                if artifact is not None and not artifact.strip():
                    raise RuntimeError("promotion callback returned an empty artifact path")
                state="promoted"
                error=None
            except Exception as exc:
                if self.rollback is None:
                    state="rollback_unavailable"
                    error=f"promotion failed ({type(exc).__name__}); manual reconciliation required"
                else:
                    try:
                        rollback_result=self.rollback(candidate_id,str(checkpoint),f"promotion failed: {type(exc).__name__}")
                        if rollback_result is not True:
                            raise RuntimeError("rollback callback did not return exactly true")
                        state="rolled_back"
                        error=f"promotion failed ({type(exc).__name__}); rollback callback completed"
                    except Exception as rollback_exc:
                        state="rollback_failed"
                        error=(f"promotion failed ({type(exc).__name__}); rollback failed "
                               f"({type(rollback_exc).__name__})")
            self.sandbox.discard(current); current=None
            return RepairResult(candidate_id,state,str(checkpoint),artifact,
                                tuple(test_results),error)
        except Exception:
            if current is not None:
                try:self.sandbox.discard(current)
                except Exception:pass
            raise
