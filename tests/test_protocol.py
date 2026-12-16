import json
from pathlib import Path
import pytest
from dcmf.config import ExperimentConfig
from dcmf.differential import build_context, get_distinguishing_condition
from dcmf.experiment import ExperimentRunner
from dcmf.evaluator import Benchmark
from dcmf.mutation import mutate_source
from dcmf.oracle import canonical, load_oracle
from dcmf.prompts import prompt_for_strategy
from dcmf.sandbox import ExecutionResult

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(
    "expr", ["x++ > 5", "f() && x", "i = 2", "x / y > 0", "x-- && y"]
)
def test_unsupported(expr):
    assert not mutate_source(f"if ({expr}) return 1;", "test")
    assert (
        get_distinguishing_condition(expr, expr.replace("&&", "||"))[-1]
        == "unsupported"
    )


def test_repeated_operator():
    mutants = mutate_source("if (a > b && c > d && e > f) return 1;", "test")
    assert mutants[2].mutated_expression == "c >= d"
    assert mutants[3].mutated_expression == "a > b && c > d || e > f"
    assert (
        build_context(mutants[3]).distinguishing_condition
        == "(a > b && c > d && e > f) != (a > b && c > d || e > f)"
    )


def test_prompt_ablation():
    m = mutate_source("if (x >= 5 && x <= 10) return 0;", "test")[0]

    def prompt(s):
        return json.loads(
            prompt_for_strategy(s, "spec", "source", [], m, build_context(m))
        )

    s3 = prompt("S3")
    assert s3.pop("distinguishing_condition") == "x == 5"
    assert s3 == prompt("S2")
    assert prompt("S1")["target_mutant"] == m.source_code
    assert "mutation_diff" not in prompt("S0")


@pytest.mark.parametrize(
    "program,text",
    [
        ("threshold", "101"),
        ("threshold", "1 2"),
        ("interval", "-1"),
        ("array_count", "1 0"),
        ("array_count", "0 0 0"),
        ("array_count", "1 0 101"),
        ("discount", "50 2"),
        ("triangle", "1 2 21"),
    ],
)
def test_invalid(program, text):
    with pytest.raises(ValueError):
        load_oracle(ROOT / "benchmarks" / program / "oracle.py")(text)


def test_normalization():
    assert canonical("  +01 \t -0") == canonical("1 0\n")
    with pytest.raises(ValueError):
        canonical("1_0")


def test_independent_trials(tmp_path):
    class Threshold:
        def compile_and_run(self, source, text):
            score = int(text)
            passed = score >= 60 if "score >= 60" in source else score > 60
            return ExecutionResult("ok", "PASS" if passed else "FAIL")

    runner = ExperimentRunner(ExperimentConfig(max_generated_tests=1), tmp_path)
    runner.run_dir.mkdir(parents=True)
    runner.key = {}
    b = Benchmark(ROOT / "benchmarks/threshold", Threshold(), 1, runner.emit)
    assert b.denominator == len(b.targets) == 1
    for repeat in (1, 2):
        row = runner.trial(b, "S4", repeat)
        assert row["valid_tests"] == row["additional_killed"] == 1
        assert row["detected_per_1000_tokens"] is None
