from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class MutantStatus(str, Enum):
    KILLED = "killed"
    SURVIVED = "survived"
    COMPILATION_ERROR = "compilation_error"
    TIMEOUT = "timeout"
    RUNTIME_ERROR = "runtime_error"
    UNRESOLVED = "unresolved"


class Mutant(BaseModel):
    mutant_id: str
    program_id: str
    mutation_type: str
    original_operator: str
    mutated_operator: str
    original_expression: str
    mutated_expression: str
    source_line: int
    position: int
    source_code: str
    status: MutantStatus = MutantStatus.UNRESOLVED


class DifferentialContext(BaseModel):
    mutation_id: str
    mutation_type: str
    source_line: int
    original_expression: str
    mutated_expression: str
    distinguishing_condition: str | None = None
    target_variables: list[str] = Field(default_factory=list)
    condition_scope: str = "local_expression"
    reachability_verified: bool = False
    propagation_verified: bool = False
    status: str


class TestCase(BaseModel):
    input: str
    source: str = "generated"


class OllamaUsage(BaseModel):
    prompt_eval_count: int | None = None
    eval_count: int | None = None
    prompt_eval_duration: int | None = None
    eval_duration: int | None = None
    total_duration: int | None = None
    load_duration: int | None = None
