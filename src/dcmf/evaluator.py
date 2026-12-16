import json
from dataclasses import asdict

import yaml

from .differential import build_context
from .mutation import mutate_file
from .oracle import canonical, load_oracle, normalize_output


class Benchmark:
    def __init__(self, path, sandbox, limit, emit):
        self.program = path.name
        self.sandbox = sandbox
        self.source = (path / "program.cpp").read_text()
        self.spec = (path / "specification.md").read_text()
        self.metadata = yaml.safe_load((path / "metadata.yaml").read_text())
        self.initial = json.loads((path / "initial_tests.json").read_text())
        self.oracle = load_oracle(path / "oracle.py")
        self.inputs = {canonical(item["input"]) for item in self.initial}
        checks = []
        for text in sorted(self.inputs):
            expected = self.oracle(text)
            self.evaluate(None, text, expected, emit)
            checks.append((text, expected))
        self.killed = 0
        self.survivors = []
        self.errors = []
        for mutant in mutate_file(path / "program.cpp"):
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
                self.survivors.append(mutant)
            emit(
                "mutants",
                {
                    **mutant.model_dump(),
                    "status": status,
                    "target": status == "survived"
                    and (limit is None or len(self.survivors) <= limit),
                    "context": build_context(mutant).model_dump(),
                },
            )
        self.targets = self.survivors[:limit]
        self.denominator = self.killed + len(self.survivors)
        if not self.denominator or "infrastructure_error" in self.errors:
            raise RuntimeError(f"{path.name}: invalid baseline {self.errors}")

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
