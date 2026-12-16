from __future__ import annotations

from typing import Callable
from .oracle import normalize_output
from .sandbox import CppSandbox
from .schemas import Mutant, MutantStatus


def evaluate_mutant(mutant: Mutant, source_original: str, sandbox: CppSandbox,
                    oracle: Callable, test_inputs: list[str]) -> dict:
    killed = 0
    unresolved = 0
    for input_text in test_inputs:
        expected = normalize_output(str(oracle(input_text)))
        original = sandbox.compile_and_run(source_original, input_text)
        if original.status == "infrastructure_error":
            return {"status": MutantStatus.UNRESOLVED, "reason": "infrastructure_error"}
        if original.status != "ok":
            return {"status": MutantStatus.UNRESOLVED, "reason": f"original_{original.status}"}
        if normalize_output(original.stdout) != expected:
            return {"status": MutantStatus.UNRESOLVED, "reason": "oracle_mismatch"}
        mutant_result = sandbox.compile_and_run(mutant.source_code, input_text)
        if mutant_result.status == "compilation_error":
            return {"status": MutantStatus.COMPILATION_ERROR}
        if mutant_result.status == "timeout":
            unresolved += 1
            continue
        if mutant_result.status != "ok":
            unresolved += 1
            continue
        if normalize_output(mutant_result.stdout) != expected:
            killed += 1
    if killed:
        return {"status": MutantStatus.KILLED}
    if unresolved:
        return {"status": MutantStatus.UNRESOLVED}
    return {"status": MutantStatus.SURVIVED}
