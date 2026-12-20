from __future__ import annotations
from pathlib import Path
import tempfile
import shutil
import pytest
from uri_core.repair import SelfRepairPipeline
from uri_core.sandbox import DockerSandboxRunner,SandboxResult,SandboxConfig

class FakeSandbox:
    def __init__(self,fail_at=None): self.calls=[]; self.fail_at=fail_at; self.discarded=[]
    def run(self,workspace,command):
        self.calls.append(tuple(command))
        root=Path(tempfile.mkdtemp(prefix="uri-fake-sandbox-"))
        out=root/"workspace"
        out.mkdir()
        for p in Path(workspace).iterdir():
            if p.is_file(): (out/p.name).write_bytes(p.read_bytes())
        ok=len(self.calls)!=self.fail_at
        return SandboxResult(0 if ok else 1,"ok" if ok else "failed","",out,False,False)
    def discard(self,result): self.discarded.append(str(result.workspace)); shutil.rmtree(result.workspace.parent,ignore_errors=True)

def pipeline(fake,approval=lambda *a:True,promote=lambda *a:None,rollback=None):
    obj=object.__new__(SelfRepairPipeline)
    obj.sandbox=fake; obj.approval=approval; obj.promote=promote; obj.rollback=rollback
    obj.max_workspace_bytes=100000
    return obj

def workspaces(tmp_path):
    base=tmp_path/"base"; candidate=tmp_path/"candidate"
    base.mkdir(); candidate.mkdir()
    (base/"main.py").write_text("old")
    (candidate/"main.py").write_text("new")
    return base,candidate

def test_repair_requires_sandbox_tests_and_explicit_approval(tmp_path):
    base,candidate=workspaces(tmp_path); fake=FakeSandbox(); calls=[]
    result=pipeline(fake,approval=lambda *a:True,promote=lambda *a:(calls.append("promote") or "/artifact/promoted")).run(
        candidate_id="candidate-1",base_workspace=base,candidate_workspace=candidate,
        checkpoint_root=tmp_path/"checkpoints",commands=(("python","-m","pytest"),("ruff","check","src")))
    assert result.state=="promoted" and result.artifact_path=="/artifact/promoted" and len(result.test_results)==2
    assert calls==["promote"] and (Path(result.checkpoint_path)/"workspace"/"main.py").read_text()=="old"

def test_failed_validation_never_promotes(tmp_path):
    base,candidate=workspaces(tmp_path); fake=FakeSandbox(fail_at=1); calls=[]
    result=pipeline(fake,promote=lambda *a:calls.append(1)).run(candidate_id="bad",
        base_workspace=base,candidate_workspace=candidate,checkpoint_root=tmp_path/"cp",
        commands=(("pytest",),))
    assert result.state=="validation_failed" and not calls

def test_approval_denial_never_promotes(tmp_path):
    base,candidate=workspaces(tmp_path); fake=FakeSandbox(); calls=[]
    result=pipeline(fake,approval=lambda *a:False,promote=lambda *a:calls.append(1)).run(
        candidate_id="denied",base_workspace=base,candidate_workspace=candidate,
        checkpoint_root=tmp_path/"cp",commands=(("pytest",),))
    assert result.state=="approval_denied" and not calls

def test_promotion_failure_invokes_rollback(tmp_path):
    base,candidate=workspaces(tmp_path); fake=FakeSandbox(); rollbacks=[]
    def promote(*args): raise RuntimeError("deploy failed")
    result=pipeline(fake,promote=promote,rollback=lambda *args:(rollbacks.append(args) or True)).run(
        candidate_id="rollback",base_workspace=base,candidate_workspace=candidate,
        checkpoint_root=tmp_path/"cp",commands=(("pytest",),))
    assert result.state=="rolled_back" and len(rollbacks)==1

def test_rollback_failure_is_reported_without_false_success(tmp_path):
    base,candidate=workspaces(tmp_path); fake=FakeSandbox()
    def promote(*args): raise RuntimeError("deploy failed")
    def rollback(*args): raise OSError("rollback failed")
    result=pipeline(fake,promote=promote,rollback=rollback).run(candidate_id="bad-rollback",
        base_workspace=base,candidate_workspace=candidate,checkpoint_root=tmp_path/"cp",
        commands=(("pytest",),))
    assert result.state=="rollback_failed"

def test_workspace_symlinks_and_invalid_commands_are_rejected(tmp_path):
    base,candidate=workspaces(tmp_path); fake=FakeSandbox()
    link=candidate/"evil"; link.symlink_to(base/"main.py")
    with pytest.raises(ValueError,match="symlinks"):
        pipeline(fake).run(candidate_id="symlink",base_workspace=base,candidate_workspace=candidate,
            checkpoint_root=tmp_path/"cp",commands=(("pytest",),))

def test_candidate_id_cannot_escape_checkpoint_root(tmp_path):
    base,candidate=workspaces(tmp_path)
    with pytest.raises(ValueError,match="safe filename"):
        pipeline(FakeSandbox()).run(candidate_id="../escape",base_workspace=base,
            candidate_workspace=candidate,checkpoint_root=tmp_path/"cp",commands=(("pytest",),))

def test_false_promotion_and_false_rollback_are_never_reported_as_success(tmp_path):
    base,candidate=workspaces(tmp_path)
    fake=FakeSandbox()
    result=pipeline(fake,promote=lambda *args:False,rollback=lambda *args:True).run(
        candidate_id="false-promote",base_workspace=base,candidate_workspace=candidate,
        checkpoint_root=tmp_path/"cp1",commands=(("pytest",),))
    assert result.state=="rolled_back"
    second_root=tmp_path/"second"
    second_root.mkdir()
    base2,candidate2=workspaces(second_root)
    result2=pipeline(FakeSandbox(),promote=lambda *args:False,rollback=lambda *args:False).run(
        candidate_id="false-rollback",base_workspace=base2,candidate_workspace=candidate2,
        checkpoint_root=tmp_path/"cp2",commands=(("pytest",),))
    assert result2.state=="rollback_failed"
