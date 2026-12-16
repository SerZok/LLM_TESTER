from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from .config import SandboxConfig


class ExecutionResult:
    def __init__(self, status: str, stdout: str = "", stderr: str = "", duration_seconds: float = 0.0):
        self.status = status
        self.stdout = stdout
        self.stderr = stderr
        self.duration_seconds = duration_seconds


class CppSandbox:
    def __init__(self, config: SandboxConfig):
        self.config = config

    def compile_and_run(self, source: str, stdin: str) -> ExecutionResult:
        with tempfile.TemporaryDirectory(prefix="dcmf_") as directory:
            workdir = Path(directory)
            source_path = workdir / "program.cpp"
            executable = workdir / "program"
            source_path.write_text(source, encoding="utf-8")
            if self.config.use_docker and shutil.which("docker"):
                return self._docker_compile_run(source_path, executable, stdin)
            return self._native_compile_run(source_path, executable, stdin)

    def _docker_compile_run(self, source_path: Path, executable: Path, stdin: str) -> ExecutionResult:
        image = "gcc:13"
        compile_command = [
            "docker", "run", "--rm", "--network", "none",
            "--cpus", self.config.cpus, "--memory", self.config.memory_limit,
            "--pids-limit", str(self.config.pids_limit),
            "-v", f"{source_path.parent}:/workspace",
            "-w", "/workspace", image,
            "g++", "-std=c++17", "-O2", "-o", "/workspace/program", "/workspace/program.cpp",
        ]
        try:
            compiled = subprocess.run(compile_command, capture_output=True, text=True,
                                      timeout=self.config.compile_timeout_seconds)
        except subprocess.TimeoutExpired:
            return ExecutionResult("timeout", stderr="compilation timed out")
        except FileNotFoundError:
            return ExecutionResult("infrastructure_error", stderr="Docker is unavailable")
        if compiled.returncode != 0:
            return ExecutionResult("compilation_error", stderr=compiled.stderr)
        run_command = [
            "docker", "run", "--rm", "--network", "none",
            "--cpus", self.config.cpus, "--memory", self.config.memory_limit,
            "--pids-limit", str(self.config.pids_limit),
            "--user", "65534:65534",
            "-v", f"{source_path.parent}:/workspace:ro",
            "-w", "/workspace", image, "/workspace/program",
        ]
        started = time.monotonic()
        try:
            completed = subprocess.run(run_command, input=stdin, capture_output=True, text=True,
                                       timeout=self.config.run_timeout_seconds)
        except subprocess.TimeoutExpired:
            return ExecutionResult("timeout", duration_seconds=time.monotonic() - started)
        status = "ok" if completed.returncode == 0 else "runtime_error"
        return ExecutionResult(status, completed.stdout, completed.stderr,
                               time.monotonic() - started)

    def _native_compile_run(self, source_path: Path, executable: Path, stdin: str) -> ExecutionResult:
        compiler = shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            return ExecutionResult("infrastructure_error", stderr="C++ compiler is unavailable")
        try:
            compiled = subprocess.run(
                [compiler, "-std=c++17", "-O2", "-o", str(executable), str(source_path)],
                capture_output=True, text=True, timeout=self.config.compile_timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            return ExecutionResult("timeout", stderr="compilation timed out")
        if compiled.returncode != 0:
            return ExecutionResult("compilation_error", stderr=compiled.stderr)
        started = time.monotonic()
        try:
            completed = subprocess.run(
                [str(executable)], input=stdin, capture_output=True, text=True,
                timeout=self.config.run_timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            return ExecutionResult("timeout", duration_seconds=time.monotonic() - started)
        status = "ok" if completed.returncode == 0 else "runtime_error"
        return ExecutionResult(status, completed.stdout, completed.stderr,
                               time.monotonic() - started)
