"""Disposable Docker-backed sandbox for generated-code validation.

This is an opt-in execution boundary. It refuses to fall back to host execution
when Docker is unavailable or the image is not pinned by digest.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence
from uuid import uuid4


class SandboxUnavailable(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SandboxConfig:
    image: str
    memory_limit: str = "512m"
    cpu_limit: str = "1.0"
    pids_limit: int = 64
    timeout_seconds: int = 120
    tmpfs_bytes: int = 64 * 1024 * 1024
    max_workspace_bytes: int = 100 * 1024 * 1024
    max_output_bytes: int = 1024 * 1024

    def __post_init__(self) -> None:
        if not isinstance(self.image, str) or not re.search(r"@sha256:[0-9a-f]{64}$", self.image):
            raise ValueError("sandbox image must be pinned by an immutable sha256 digest")
        if not isinstance(self.memory_limit, str) or not re.fullmatch(r"[1-9][0-9]*(?:[kKmMgG])?", self.memory_limit):
            raise ValueError("memory_limit must be a positive Docker memory quantity")
        if not isinstance(self.cpu_limit, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", self.cpu_limit) or float(self.cpu_limit) <= 0:
            raise ValueError("cpu_limit must be a positive CPU quantity")
        for name in ("pids_limit", "timeout_seconds", "tmpfs_bytes",
                     "max_workspace_bytes", "max_output_bytes"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True, slots=True)
class SandboxResult:
    exit_code: int
    stdout: str
    stderr: str
    workspace: Path
    timed_out: bool
    output_truncated: bool

    @property
    def success(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


class DockerSandboxRunner:
    """Runs commands in a disposable, resource-bounded, network-disabled container.

    The source workspace is copied to a temporary host directory. The container
    sees only that directory, has no network, no capabilities, a read-only root
    filesystem, a non-root UID, bounded memory/CPU/PIDs/tmpfs and no-new-privileges.
    """

    def __init__(self, config: SandboxConfig, docker_binary: str = "docker") -> None:
        if not isinstance(config, SandboxConfig):
            raise TypeError("config must be a SandboxConfig")
        if not isinstance(docker_binary, str) or not docker_binary.strip():
            raise ValueError("docker_binary must be a non-empty string")
        self.config = config
        self.docker_binary = docker_binary

    def _workspace_size(self, source: Path) -> int:
        total = 0
        for path in source.rglob("*"):
            if path.is_symlink():
                raise ValueError("sandbox workspace must not contain symlinks")
            if path.is_file():
                total += path.stat().st_size
                if total > self.config.max_workspace_bytes:
                    raise ValueError("sandbox workspace exceeds configured size limit")
        return total

    def run(
        self,
        workspace: str | Path,
        command: Sequence[str],
        *,
        environment: dict[str, str] | None = None,
    ) -> SandboxResult:
        docker = shutil.which(self.docker_binary)
        if docker is None:
            raise SandboxUnavailable("Docker is unavailable; host execution fallback is forbidden")
        source = Path(workspace).resolve(strict=True)
        if not source.is_dir():
            raise ValueError("workspace must be a directory")
        if not isinstance(command, (list, tuple)) or not command:
            raise ValueError("command must be a non-empty argument sequence")
        if any(not isinstance(arg, str) or not arg or "\x00" in arg for arg in command):
            raise ValueError("command arguments must be non-empty strings without NUL")
        env = {} if environment is None else environment
        if not isinstance(env, dict):
            raise TypeError("environment must be a dictionary")
        for key, value in env.items():
            if not isinstance(key, str) or not re.fullmatch(r"[A-Z_][A-Z0-9_]*", key):
                raise ValueError("environment keys must be uppercase identifiers")
            if not isinstance(value, str) or "\x00" in value:
                raise ValueError("environment values must be strings without NUL")

        self._workspace_size(source)
        temporary_root = Path(tempfile.mkdtemp(prefix="uri-sandbox-"))
        copied_workspace = temporary_root / "workspace"
        try:
            shutil.copytree(source, copied_workspace, symlinks=True)
            self._workspace_size(copied_workspace)
            for path in (copied_workspace, *copied_workspace.rglob("*")):
                if path.is_symlink():
                    raise ValueError("sandbox workspace must not contain symlinks")
                if path.is_dir():
                    path.chmod(0o755)
                elif path.is_file():
                    path.chmod(0o644)
            name = f"uri-sandbox-{uuid4().hex}"
            args = [
                docker, "run", "--rm", "--pull=never", "--name", name,
                "--network=none", "--read-only", "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--pids-limit", str(self.config.pids_limit),
                "--memory", self.config.memory_limit, "--cpus", self.config.cpu_limit,
                "--user", "65532:65532",
                # Container-only tmpfs mount is intentionally ephemeral and noexec.
                "--tmpfs", f"/tmp:rw,noexec,nosuid,nodev,size={self.config.tmpfs_bytes}",  # nosec B108
                "--mount", f"type=bind,src={copied_workspace},dst=/workspace",
                "--workdir", "/workspace",
            ]
            for key, value in sorted(env.items()):
                args.extend(["--env", f"{key}={value}"])
            args.extend([self.config.image, *command])
            process = subprocess.Popen(
                args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, shell=False,
                env={"PATH": os.environ.get("PATH", "")},
            )
            buffers = [bytearray(), bytearray()]
            truncated = [False, False]

            def drain(stream, index):
                while True:
                    chunk = stream.read(65536)
                    if not chunk:
                        break
                    remaining = self.config.max_output_bytes - len(buffers[index])
                    if remaining > 0:
                        buffers[index].extend(chunk[:remaining])
                    if len(chunk) > remaining:
                        truncated[index] = True

            readers = [
                threading.Thread(target=drain, args=(process.stdout, 0), daemon=True),
                threading.Thread(target=drain, args=(process.stderr, 1), daemon=True),
            ]
            for reader in readers:
                reader.start()
            timed_out = False
            try:
                process.wait(timeout=self.config.timeout_seconds)
            except subprocess.TimeoutExpired:
                timed_out = True
                subprocess.run(
                    [docker, "kill", name], stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=10, check=False, shell=False,
                    env={"PATH": os.environ.get("PATH", "")},
                )
                process.kill()
                process.wait()
            for reader in readers:
                reader.join(timeout=5)
            return SandboxResult(
                -1 if timed_out else process.returncode,
                bytes(buffers[0]).decode("utf-8", errors="replace"),
                bytes(buffers[1]).decode("utf-8", errors="replace"),
                copied_workspace, timed_out, any(truncated),
            )
        except Exception:
            shutil.rmtree(temporary_root, ignore_errors=True)
            raise

    @staticmethod
    def discard(result: SandboxResult) -> None:
        if not isinstance(result, SandboxResult):
            raise TypeError("result must be a SandboxResult")
        shutil.rmtree(result.workspace.parent, ignore_errors=True)

    @staticmethod
    def promote(result: SandboxResult, destination: str | Path, *, approved: bool = False) -> Path:
        """Copy a successful sandbox workspace after explicit review and approval."""
        if not isinstance(result, SandboxResult) or not result.success:
            raise ValueError("only a successful sandbox result can be promoted")
        if approved is not True:
            raise PermissionError("sandbox artifact promotion requires explicit approval")
        target = Path(destination)
        if target.exists():
            raise FileExistsError("promotion destination already exists")
        shutil.copytree(result.workspace, target, symlinks=False)
        return target
