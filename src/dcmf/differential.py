from __future__ import annotations

import re
from .schemas import DifferentialContext
from .mutation import MUTATIONS


COMPARISON_RE = re.compile(
    r"^\s*([A-Za-z_]\w*(?:\s*[-+*/]\s*[A-Za-z0-9_]+)?)\s*(>=|>|<=|<|==|!=)\s*"
    r"([A-Za-z_]\w*|\d+)\s*$"
)


def get_distinguishing_condition(original_expression: str, mutated_expression: str) -> tuple[str | None, list[str], str]:
    original_match = COMPARISON_RE.match(original_expression)
    mutated_match = COMPARISON_RE.match(mutated_expression)
    if original_match and mutated_match:
        left, original_operator, right = original_match.groups()
        _, mutated_operator, _ = mutated_match.groups()
        if left == mutated_match.group(1) and right == mutated_match.group(3):
            variables = re.findall(r"[A-Za-z_]\w*", left)
            if right.isidentifier():
                variables.extend(re.findall(r"[A-Za-z_]\w*", right))
            if {original_operator, mutated_operator} in ({"==", "!="}, {"!=","=="}):
                return "true", list(dict.fromkeys(variables)), "supported"
            if {original_operator, mutated_operator} <= {">=", ">"} or {original_operator, mutated_operator} <= {"<=", "<"}:
                if right.isdigit():
                    return f"{left.strip()} == {right}", list(dict.fromkeys(variables)), "supported"
                return f"{left.strip()} == {right}", list(dict.fromkeys(variables)), "supported"
    for operator in ("&&", "||"):
        if operator in original_expression and MUTATIONS[operator] in mutated_expression:
            operands = re.split(r"\s*(?:&&|\|\|)\s*", original_expression)
            if len(operands) == 2:
                variables = re.findall(r"[A-Za-z_]\w*", original_expression)
                return "A XOR B", list(dict.fromkeys(variables)), "supported"
    return None, re.findall(r"[A-Za-z_]\w*", original_expression), "unsupported"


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
