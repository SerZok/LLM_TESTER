from __future__ import annotations

import hashlib
import subprocess
import time
import uuid
from dataclasses import dataclass

from .config import SandboxConfig


@dataclass
class ExecutionResult:
    status: str
    stdout: str = ""
    stderr: str = ""
    duration_seconds: float = 0.0


class CppSandbox:
    """One disposable, offline container per run. Only benchmark source is compiled."""

    def __init__(self, config: SandboxConfig):
        self.config = config
        self.name = "dcmf-" + uuid.uuid4().hex
        self.compiled = {}
        self.info = {}

    def __enter__(self):
        cfg = self.config
        args = [
            "docker",
            "run",
            "--rm",
            "-d",
            "--name",
            self.name,
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,exec,nosuid,size=64m,mode=1777",
            "--user",
            "65534:65534",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--ulimit",
            f"nproc={cfg.pids_limit}:{cfg.pids_limit}",
            "--ulimit",
            "fsize=8388608:8388608",
            "-w",
            "/tmp",
        ]
        if cfg.cgroups:
            args.extend(
                [
                    "--cpus",
                    cfg.cpus,
                    "--memory",
                    cfg.memory_limit,
                    "--pids-limit",
                    str(cfg.pids_limit),
                ]
            )
        try:
            proc = subprocess.run(
                args + ["--pull=never", cfg.image, "sleep", "infinity"],
                timeout=30,
                text=True,
                capture_output=True,
            )
            if proc.returncode:
                raise RuntimeError(proc.stderr)
            check = self._exec(
                ["sh", "-c", "g++ --version && cat /proc/self/limits"], "", 5
            )
            if check.status != "ok":
                raise RuntimeError(check.stderr)
            self.info = {
                "compiler_and_limits": check.stdout,
                "image_id": subprocess.check_output(
                    ["docker", "inspect", "-f", "{{.Image}}", self.name],
                    text=True,
                    timeout=5,
                ).strip(),
            }
            self.compiled.clear()
            return self
        except Exception:
            self.__exit__()
            raise

    def __exit__(self, *args):
        subprocess.run(
            ["docker", "rm", "-f", self.name], capture_output=True, timeout=15
        )

    def _exec(self, command, stdin, seconds):
        start = time.monotonic()
        try:
            proc = subprocess.run(
                [
                    "docker",
                    "exec",
                    "-i",
                    self.name,
                    "sh",
                    "-c",
                    'ulimit -v "$1" && shift && exec "$@"',
                    "sh",
                    str(int(self.config.memory_limit[:-1]) * 1024),
                    "timeout",
                    "-s",
                    "KILL",
                    str(seconds),
                    *command,
                ],
                input=stdin,
                capture_output=True,
                text=True,
                timeout=seconds + 5,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ExecutionResult("infrastructure_error", stderr=str(exc))
        status = {
            0: "ok",
            124: "timeout",
            137: "timeout",
            125: "infrastructure_error",
            126: "infrastructure_error",
            127: "infrastructure_error",
        }.get(proc.returncode, "runtime_error")
        if "Error response from daemon" in proc.stderr:
            status = "infrastructure_error"
        return ExecutionResult(
            status, proc.stdout, proc.stderr, time.monotonic() - start
        )

    def compile_and_run(self, source: str, stdin: str):
        path = "/tmp/" + hashlib.sha256(source.encode()).hexdigest()
        if path not in self.compiled:
            result = self._exec(
                ["g++", "-x", "c++", "-std=c++17", "-O2", "-o", path, "-"],
                source,
                self.config.compile_timeout_seconds,
            )
            if result.status == "runtime_error":
                result.status = "compilation_error"
            self.compiled[path] = result
        result = self.compiled[path]
        if result.status != "ok":
            return result
        return self._exec([path], stdin, self.config.run_timeout_seconds)
