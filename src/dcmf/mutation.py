from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .schemas import Mutant

MUTATIONS = {
    ">=": ">",
    ">": ">=",
    "<=": "<",
    "<": "<=",
    "==": "!=",
    "!=": "==",
    "&&": "||",
    "||": "&&",
}

# Operators are recognized outside comments and C++ string/character literals.
TOKEN_RE = re.compile(
    r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|(?:>=|<=|==|!=|&&|\|\||>|<)",
    re.DOTALL,
)


# Restricted grammar for single-line conditions in the integer benchmarks.
NAME = r"[A-Za-z_]\w*"
ATOM = rf"(?:{NAME}|[0-9]+)"
COMPARISON = rf"({NAME}(?:\s*\+\s*{NAME})?)\s*(>=|<=|==|!=|>|<)\s*({ATOM})"
TERM = rf"(?:{COMPARISON}|{NAME})"
PURE = re.compile(rf"{TERM}(?:\s*(?:&&|\|\|)\s*{TERM})*")
CONTROL = re.compile(r"\b(?:if|while|for)\s*\(([^()\n]*)\)")


def _sites(source):
    def mask(match):
        value = match.group()
        return value if value in MUTATIONS else re.sub(r"[^\n]", " ", value)

    clean = TOKEN_RE.sub(mask, source)
    for control in CONTROL.finditer(clean):
        parts = control[1].split(";")
        loop = control[0].startswith("for")
        if len(parts) != (3 if loop else 1):
            continue
        start = control.start(1) + (len(parts[0]) + 1 if loop else 0)
        condition = parts[1 if loop else 0]
        if source[start : start + len(condition)] != condition or not PURE.fullmatch(
            condition.strip()
        ):
            continue
        for match in TOKEN_RE.finditer(condition):
            op = match.group()
            lo, hi = 0, len(condition)
            if op not in ("&&", "||"):
                lo = max(
                    condition.rfind("&&", 0, match.start()),
                    condition.rfind("||", 0, match.start()),
                )
                lo = lo + 2 if lo >= 0 else 0
                hi = min(
                    (
                        i
                        for i in (
                            condition.find("&&", match.end()),
                            condition.find("||", match.end()),
                        )
                        if i >= 0
                    ),
                    default=hi,
                )
            original = condition[lo:hi].strip()
            changed = (
                condition[lo : match.start()]
                + MUTATIONS[op]
                + condition[match.end() : hi]
            ).strip()
            yield op, start + match.start(), original, changed


def find_mutatable_tokens(source: str):
    for op, pos, _, _ in _sites(source):
        yield op, pos


def mutate_source(
    source: str, program_id: str, limit: int | None = None
) -> list[Mutant]:
    mutants: list[Mutant] = []
    for operator, position, original_expression, mutated_expression in _sites(source):
        line_number = source.count("\n", 0, position) + 1
        mutated_source = (
            source[:position] + MUTATIONS[operator] + source[position + len(operator) :]
        )
        digest = hashlib.sha256(
            f"{program_id}:{position}:{operator}:{MUTATIONS[operator]}".encode()
        ).hexdigest()[:12]
        mutants.append(
            Mutant(
                mutant_id=f"{program_id}_{digest}",
                program_id=program_id,
                mutation_type="relational_boundary"
                if operator not in ("&&", "||")
                else "logical",
                original_operator=operator,
                mutated_operator=MUTATIONS[operator],
                original_expression=original_expression,
                mutated_expression=mutated_expression,
                source_line=line_number,
                position=position,
                source_code=mutated_source,
            )
        )
        if limit is not None and len(mutants) >= limit:
            break
    return mutants


def mutate_file(
    path: str | Path, program_id: str | None = None, limit: int | None = None
) -> list[Mutant]:
    path = Path(path)
    pid = program_id or path.parent.name
    return mutate_source(path.read_text(encoding="utf-8"), pid, limit)


def extended_mutants(path):
    """Use reviewed single-site edits only, no global arithmetic replacement."""
    import json

    path = Path(path)
    source = path.read_text(encoding="utf-8")
    program = path.parent.name
    mutants = mutate_source(source, program)
    for m in mutants:
        line = source.splitlines()[m.source_line - 1].lstrip()
        if line.startswith(("for (", "while (")):
            m.mutation_type = "loop"
    manifest = path.with_name("mutations.json")
    if not manifest.exists():
        return mutants
    for edit in json.loads(manifest.read_text(encoding="utf-8"))["extra"]:
        a, b, kind = edit["before"], edit["after"], edit["kind"]
        if (
            source.count(a) != 1
            or a == b
            or kind not in ("inversion", "arithmetic", "constant")
        ):
            raise ValueError(f"ambiguous or unsupported mutation {edit}")
        pos = source.index(a)
        changed = source[:pos] + b + source[pos + len(a) :]
        digest = hashlib.sha256(changed.encode()).hexdigest()[:12]
        mutants.append(
            Mutant(
                mutant_id=program + "_" + digest,
                program_id=program,
                mutation_type=kind,
                original_operator=a,
                mutated_operator=b,
                original_expression=a,
                mutated_expression=b,
                source_line=source.count("\n", 0, pos) + 1,
                position=pos,
                source_code=changed,
            )
        )
    return mutants
