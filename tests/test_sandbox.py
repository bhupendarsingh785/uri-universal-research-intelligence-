from __future__ import annotations

import io
import subprocess
from pathlib import Path

import pytest

from uri_core.sandbox import (
    DockerSandboxRunner, SandboxConfig, SandboxResult, SandboxUnavailable,
)


IMAGE = "python:3.13-slim@sha256:" + "a" * 64


def test_sandbox_config_requires_digest_and_valid_limits():
    with pytest.raises(ValueError, match="digest"):
        SandboxConfig("python:latest")
    with pytest.raises(ValueError, match="CPU"):
        SandboxConfig(IMAGE, cpu_limit="0")
    assert SandboxConfig(IMAGE).timeout_seconds == 120


def test_sandbox_refuses_host_execution_when_docker_missing(tmp_path, monkeypatch):
    monkeypatch.setattr("uri_core.sandbox.shutil.which", lambda _: None)
    runner = DockerSandboxRunner(SandboxConfig(IMAGE))
    with pytest.raises(SandboxUnavailable, match="fallback is forbidden"):
        runner.run(tmp_path, ["python", "-V"])


def test_sandbox_rejects_symlinks_and_invalid_commands(tmp_path, monkeypatch):
    monkeypatch.setattr("uri_core.sandbox.shutil.which", lambda _: "/usr/bin/docker")
    runner = DockerSandboxRunner(SandboxConfig(IMAGE))
    (tmp_path / "link").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="symlinks"):
        runner.run(tmp_path, ["python", "-V"])
    clean = tmp_path / "clean"
    clean.mkdir()
    with pytest.raises(ValueError, match="argument sequence"):
        runner.run(clean, [])


def test_sandbox_invocation_is_network_disabled_and_output_bounded(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "main.py").write_text("print('ok')", encoding="utf-8")
    monkeypatch.setattr("uri_core.sandbox.shutil.which", lambda _: "/usr/bin/docker")
    captured = {}

    class FakeProcess:
        def __init__(self, args, **kwargs):
            captured["args"] = args
            self.stdout = io.BytesIO(b"abcdefgh")
            self.stderr = io.BytesIO(b"warning")
            self.returncode = 0
        def wait(self, timeout=None):
            return 0
        def kill(self):
            raise AssertionError("should not kill a successful run")

    monkeypatch.setattr("uri_core.sandbox.subprocess.Popen", FakeProcess)
    runner = DockerSandboxRunner(SandboxConfig(IMAGE, max_output_bytes=4))
    result = runner.run(workspace, ["python", "main.py"])
    assert result.success
    assert result.stdout == "abcd"
    assert result.stderr == "warn"
    assert result.output_truncated
    assert "--network=none" in captured["args"]
    assert "--cap-drop=ALL" in captured["args"]
    assert "--read-only" in captured["args"]
    assert "--user" in captured["args"]


def test_sandbox_promotion_requires_approval(tmp_path):
    workspace = tmp_path / "result"
    workspace.mkdir()
    result = SandboxResult(0, "", "", workspace, False, False)
    with pytest.raises(PermissionError, match="approval"):
        DockerSandboxRunner.promote(result, tmp_path / "promoted")
    promoted = DockerSandboxRunner.promote(result, tmp_path / "promoted", approved=True)
    assert promoted.is_dir()


def test_sandbox_discard_removes_temporary_workspace(tmp_path):
    root = tmp_path / "temp"
    workspace = root / "workspace"
    workspace.mkdir(parents=True)
    result = SandboxResult(1, "", "", workspace, False, False)
    DockerSandboxRunner.discard(result)
    assert not root.exists()
