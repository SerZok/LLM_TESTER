from __future__ import annotations

import hashlib
import re
from pathlib import Path
from .schemas import Mutant


MUTATIONS = {
    ">=": ">", ">": ">=", "<=": "<", "<": "<=",
    "==": "!=", "!=": "==", "&&": "||", "||": "&&",
}

# Operators are recognized outside comments and C++ string/character literals.
TOKEN_RE = re.compile(
    r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|(?:>=|<=|==|!=|&&|\|\||>|<)",
    re.DOTALL,
)


def find_mutatable_tokens(source: str):
    for match in TOKEN_RE.finditer(source):
        token = match.group(0)
        if token in MUTATIONS:
            position = match.start()
            line_start = source.rfind("\n", 0, position) + 1
            line = source[line_start: position].split("//", 1)[0]
            if source[line_start:].startswith("#include"):
                continue
            before = source[position - 1] if position > 0 else ""
            after = source[position + len(token): position + len(token) + 1]
            if token in ("<", ">") and (before in "<>" or after in "<>"):
                continue
            yield token, match.start()


def expression_at(source: str, position: int) -> tuple[str, str, int]:
    line_start = source.rfind("\n", 0, position) + 1
    line_end = source.find("\n", position)
    if line_end == -1:
        line_end = len(source)
    raw_line = source[line_start:line_end]
    line = raw_line.strip()
    line_number = source.count("\n", 0, position) + 1
    mutated = line
    original_operator = source[position: position + 2] if source[position: position + 2] in MUTATIONS else source[position]
    operator_length = len(original_operator)
    leading_whitespace = len(raw_line) - len(raw_line.lstrip())
    local_position = position - line_start - leading_whitespace
    new_operator = MUTATIONS[original_operator]
    mutated_line = line[:local_position] + new_operator + line[local_position + operator_length:]

    open_position = line.rfind("(", 0, local_position)
    close_position = line.find(")", local_position)
    if open_position != -1:
        left = open_position + 1
        right = close_position if close_position != -1 else len(line)
    else:
        left = 0
        right = len(line)
    original_expression = line[left:right].strip()
    if not original_expression:
        original_expression = line
    segment_operator_offset = original_expression.find(original_operator)
    if segment_operator_offset == -1:
        mutated_expression = mutated_line
    else:
        mutated_expression = (
            original_expression[:segment_operator_offset]
            + new_operator
            + original_expression[segment_operator_offset + operator_length:]
        )
    return original_expression, mutated_expression, line_number


def mutate_source(source: str, program_id: str, limit: int | None = None) -> list[Mutant]:
    mutants: list[Mutant] = []
    for operator, position in find_mutatable_tokens(source):
        original_expression, mutated_expression, line_number = expression_at(source, position)
        mutated_source = source[:position] + MUTATIONS[operator] + source[position + len(operator):]
        digest = hashlib.sha256(
            f"{program_id}:{position}:{operator}:{MUTATIONS[operator]}".encode()
        ).hexdigest()[:12]
        mutants.append(Mutant(
            mutant_id=f"{program_id}_{digest}",
            program_id=program_id,
            mutation_type="relational_boundary" if operator not in ("&&", "||") else "logical",
            original_operator=operator,
            mutated_operator=MUTATIONS[operator],
            original_expression=original_expression,
            mutated_expression=mutated_expression,
            source_line=line_number,
            position=position,
            source_code=mutated_source,
        ))
        if limit is not None and len(mutants) >= limit:
            break
    return mutants


def mutate_file(path: str | Path, program_id: str | None = None, limit: int | None = None) -> list[Mutant]:
    path = Path(path)
    pid = program_id or path.parent.name
    return mutate_source(path.read_text(encoding="utf-8"), pid, limit)
