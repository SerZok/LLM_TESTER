from __future__ import annotations

import json

from .schemas import DifferentialContext


def _base(
    specification: str,
    source: str,
    initial_tests: list[dict],
    mutation=None,
    full_mutant=False,
    mutation_diff=False,
    differential: DifferentialContext | None = None,
) -> str:
    payload = {
        "task": "Generate only test input strings for the C++ program.",
        "specification": specification,
        "source_code": source,
        "initial_tests": initial_tests,
        "output_format": {"test_cases": [{"input": "string passed to cin"}]},
        "rules": [
            "Return valid JSON only.",
            "Do not provide expected results.",
            "Do not provide executable code.",
            "Use one test case per input string.",
            "Inputs must fit the specification.",
        ],
    }
    if full_mutant and mutation:
        payload["target_mutant"] = mutation.source_code
    if mutation_diff and mutation:
        payload["mutation_diff"] = {
            "original_operator": mutation.original_operator,
            "mutated_operator": mutation.mutated_operator,
            "original_expression": mutation.original_expression,
            "mutated_expression": mutation.mutated_expression,
        }
    if differential and differential.distinguishing_condition:
        payload["distinguishing_condition"] = differential.distinguishing_condition
    return json.dumps(payload, ensure_ascii=False, indent=2)


def prompt_for_strategy(
    strategy: str,
    specification: str,
    source: str,
    initial_tests: list[dict],
    mutation=None,
    differential: DifferentialContext | None = None,
) -> str:
    return _base(
        specification,
        source,
        initial_tests,
        mutation,
        full_mutant=strategy == "S1",
        mutation_diff=strategy in ("S2", "S3"),
        differential=differential if strategy == "S3" else None,
    )
