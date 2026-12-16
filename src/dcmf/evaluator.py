import json
from dataclasses import asdict

import yaml

from .differential import analysis, build_context
from .domains import finite_domain, normalize
from .mutation import extended_mutants, mutate_file
from .oracle import load_oracle, normalize_output


class Benchmark:
    def __init__(self, path, sandbox, limit, emit, config=None):
        self.program = path.name
        self.sandbox = sandbox
        self.source = (path / "program.cpp").read_text(encoding="utf-8")
        self.spec = (path / "specification.md").read_text(encoding="utf-8")
        self.metadata = yaml.safe_load(
            (path / "metadata.yaml").read_text(encoding="utf-8")
        )
        self.initial = json.loads(
            (path / "initial_tests.json").read_text(encoding="utf-8")
        )
        self.oracle = load_oracle(path / "oracle.py")
        self.inputs = {normalize(self.metadata, item["input"]) for item in self.initial}
        checks = []
        for text in sorted(self.inputs):
            expected = self.oracle(text)
            self.evaluate(None, text, expected, emit)
            checks.append((text, expected))
        self.killed = 0
        self.survivors = []
        self.errors = []
        self.baseline = {}
        self.equivalent = 0
        self.types = {}
        eligible = []
        extended = config and config.advanced
        generate = (
            extended_mutants if config and config.extended_mutations else mutate_file
        )
        for mutant in generate(path / "program.cpp"):
            self.types[mutant.mutant_id] = mutant.mutation_type
            equivalence = "unknown"
            outcomes = []
            for text, expected in checks:
                outcome = self.evaluate(mutant, text, expected, emit)
                outcomes.append(outcome)
                if outcome not in ("killed", "survived"):
                    break
            if outcomes[-1] not in ("killed", "survived"):
                status = outcomes[-1]
                self.errors.append(status)
            elif "killed" in outcomes:
                self.killed += 1
                status = "killed"
            else:
                status = "survived"
                if config and config.exhaustive_limit:
                    equivalence = self.check_equivalence(
                        mutant, config.exhaustive_limit, emit
                    )
                if equivalence == "exhaustive":
                    self.equivalent += 1
                    status = "equivalent"
                else:
                    self.survivors.append(mutant)
                    if not extended or build_context(mutant).status == "supported":
                        eligible.append(mutant)
            self.baseline[mutant.mutant_id] = status
            emit(
                "mutants",
                {
                    **mutant.model_dump(),
                    "status": status,
                    "target": status == "survived"
                    and mutant in eligible
                    and (limit is None or len(eligible) <= limit),
                    "context": analysis(mutant, self.metadata)
                    if extended
                    else build_context(mutant).model_dump(),
                    "equivalence": equivalence
                    if status in ("survived", "equivalent")
                    else ("refuted" if status == "killed" else "unknown"),
                },
            )
        self.targets = eligible[:limit]
        self.denominator = self.killed + len(self.survivors)
        if not self.denominator or "infrastructure_error" in self.errors:
            raise RuntimeError(f"{path.name}: invalid baseline {self.errors}")

    def check_equivalence(self, mutant, limit, emit):
        domain = finite_domain(self.metadata, limit)
        if domain is None:
            return "unknown"

        def record(kind, data):
            emit(kind, {**data, "phase": "exhaustive"})

        checked = 0
        for text in domain:
            try:
                expected = self.oracle(text)
            except ValueError:
                continue
            self.evaluate(None, text, expected, record)
            outcome = self.evaluate(mutant, text, expected, record)
            if outcome == "killed":
                return "refuted"
            if outcome != "survived":
                self.errors.append(outcome)
                return "unknown"
            checked += 1
        return "exhaustive" if checked else "unknown"

    def evaluate(self, mutant, text, expected, emit):
        result = self.sandbox.compile_and_run(
            mutant.source_code if mutant else self.source, text
        )
        outcome = result.status
        if outcome == "ok":
            same = normalize_output(result.stdout) == normalize_output(str(expected))
            outcome = (
                ("survived" if same else "killed")
                if mutant
                else ("ok" if same else "oracle_mismatch")
            )
        emit(
            "evaluations",
            {
                "mutant_id": mutant.mutant_id if mutant else None,
                "input": text,
                "expected": expected,
                "outcome": outcome,
                **asdict(result),
            },
        )
        if not mutant and outcome != "ok":
            raise RuntimeError(
                f"{self.program}: original {outcome} on {text!r}: {result.stderr}"
            )
        return outcome
