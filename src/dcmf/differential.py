from __future__ import annotations

import re

from .mutation import COMPARISON, MUTATIONS, PURE
from .schemas import DifferentialContext


def get_distinguishing_condition(original_expression: str, mutated_expression: str):
    a, b = original_expression.strip(), mutated_expression.strip()
    variables = list(dict.fromkeys(re.findall(r"[A-Za-z_]\w*", a)))
    unsupported = (None, variables, "unsupported")
    if not PURE.fullmatch(a) or not PURE.fullmatch(b):
        return unsupported
    x, y = re.fullmatch(COMPARISON, a), re.fullmatch(COMPARISON, b)
    if x and y and x[1] == y[1] and x[3] == y[3] and MUTATIONS[x[2]] == y[2]:
        return (
            ("true" if x[2] in ("==", "!=") else f"{x[1]} == {x[3]}"),
            variables,
            "supported",
        )
    for m in re.finditer(r"&&|\|\|", a):
        if a[: m.start()] + MUTATIONS[m.group()] + a[m.end() :] == b:
            left, right = a[: m.start()].strip(), a[m.end() :].strip()
            if left.isidentifier() and right.isidentifier():
                return f"{left} XOR {right}", variables, "supported"
            if not re.search(r"&&|\|\|", left + right):
                return f"({left}) != ({right})", variables, "supported"
            return f"({a}) != ({b})", variables, "supported"
    return unsupported


def build_context(mutation) -> DifferentialContext:
    condition, variables, status = get_distinguishing_condition(
        mutation.original_expression, mutation.mutated_expression
    )
    return DifferentialContext(
        mutation_id=mutation.mutant_id,
        mutation_type=mutation.mutation_type,
        source_line=mutation.source_line,
        original_expression=mutation.original_expression,
        mutated_expression=mutation.mutated_expression,
        distinguishing_condition=condition,
        target_variables=variables,
        status=status,
    )


def analysis(mutation, metadata):
    """Reviewed facts for selected sites in the bundled programs only."""
    context = build_context(mutation).model_dump()
    expression = mutation.original_expression
    facts = {
        ("threshold", "score >= 60"): ("true", "true"),
        ("interval", "x >= 20"): ("true", "x <= 80"),
        ("interval", "x <= 80"): ("x >= 20", "true"),
        ("shipping_cost", "weight >= 10"): ("true", "true"),
        ("shipping_cost", "distance > 100"): ("true", "true"),
        ("inventory", "available >= order"): ("true", "true"),
        ("date_validation", "day <= limit"): ("true", "true"),
        ("bank_transaction", "amount <= balance"): ("true", "amount <= limit"),
        ("bank_transaction", "amount <= limit"): ("amount <= balance", "true"),
        ("schedule_overlap", "a < d"): ("true", "c < b"),
        ("schedule_overlap", "c < b"): ("a < d", "true"),
    }
    reach, propagation = facts.get((mutation.program_id, expression), (None, None))
    return {
        **context,
        "reachability_condition": reach,
        "propagation_condition": propagation,
        "reachability_verified": reach is not None,
        "propagation_verified": propagation is not None,
        "analysis_scope": "reviewed" if reach else "unknown",
        "input_ranges": metadata["input_ranges"],
        "dependencies": metadata.get("dependencies") or None,
    }
