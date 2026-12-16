from __future__ import annotations

from pathlib import Path
from typing import Literal
import yaml
from pydantic import BaseModel, Field


class OllamaConfig(BaseModel):
    host: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5-coder:1.5b"
    temperature: float = 0.2
    seed: int = 42
    num_predict: int = 512
    num_ctx: int = 4096
    timeout_seconds: float = 120.0
    retries: int = 2


class SandboxConfig(BaseModel):
    use_docker: bool = True
    compile_timeout_seconds: float = 30.0
    run_timeout_seconds: float = 2.0
    memory_limit: str = "256m"
    cpus: str = "1"
    pids_limit: int = 64


class ExperimentConfig(BaseModel):
    run_name: str = "smoke"
    benchmark_ids: list[str] = Field(default_factory=lambda: ["threshold"])
    strategies: list[str] = Field(default_factory=lambda: ["S0", "S1", "S2", "S3", "S4"])
    repeats: int = 1
    target_mutant_limit: int | None = None
    max_requests: int = 5
    max_generated_tests: int = 20
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)


def load_config(path: str | Path) -> ExperimentConfig:
    with open(path, "r", encoding="utf-8") as stream:
        return ExperimentConfig.model_validate(yaml.safe_load(stream) or {})
