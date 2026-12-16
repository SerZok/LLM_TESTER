from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class OllamaConfig(BaseModel):
    enforce_quota: bool = True
    host: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5-coder:1.5b"
    temperature: float = 0.2
    seed: int = 42
    num_predict: int = Field(512, gt=0)
    num_ctx: int = Field(4096, gt=0)
    timeout_seconds: float = Field(120.0, gt=0)
    retries: Literal[0] = 0


class SandboxConfig(BaseModel):
    use_docker: Literal[True] = True
    cgroups: bool = True
    image: str = "gcc:13"
    compile_timeout_seconds: float = Field(30.0, gt=0)
    run_timeout_seconds: float = Field(2.0, gt=0)
    memory_limit: str = Field("256m", pattern=r"^[1-9][0-9]*m$")
    cpus: str = "1"
    pids_limit: int = Field(64, gt=0)


class ExperimentConfig(BaseModel):
    run_name: str = "smoke"
    benchmark_ids: list[str] = Field(default_factory=lambda: ["threshold"])
    strategies: list[Literal["S0", "S1", "S2", "S3", "S4"]] = Field(
        default_factory=lambda: ["S0", "S1", "S2", "S3", "S4"]
    )
    repeats: int = Field(1, gt=0)
    target_mutant_limit: int | None = Field(None, gt=0)
    max_requests: int = Field(5, gt=0)
    max_generated_tests: int = Field(20, gt=0)
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)


def load_config(path: str | Path) -> ExperimentConfig:
    with open(path, "r", encoding="utf-8") as stream:
        return ExperimentConfig.model_validate(yaml.safe_load(stream) or {})
