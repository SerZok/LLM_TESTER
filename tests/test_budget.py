"""Small in-memory protocol fixtures. No generated experiment artifacts."""

import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from dcmf.analysis_report import aggregate
from dcmf.config import ExperimentConfig, load_config
from dcmf.differential import build_context
from dcmf.evaluator import Benchmark
from dcmf.mutation import extended_mutants
from dcmf.sandbox import ExecutionResult
from dcmf.schemas import OllamaUsage
from dcmf.trial import Trial

ROOT = Path(__file__).parents[1]


def example(strategy, batches, budget=4, **options):
    events = []

    class Sandbox:
        def compile_and_run(self, source, text):
            x = int(text)
            left = x >= 20 if "x >= 20" in source else x > 20
            right = x <= 80 if "x <= 80" in source else x < 80
            inside = (left or right) if "||" in source else (left and right)
            return ExecutionResult("ok", "IN" if inside else "OUT")

    def generate(prompt, seed, quota):
        return (
            [{"input": x} for x in batches.pop(0)],
            OllamaUsage(prompt_eval_count=50, eval_count=10),
            {"malformed": False},
        )

    cfg = ExperimentConfig(strategies=[strategy], budgets=[budget], **options)
    b = Benchmark(ROOT / "benchmarks/interval", Sandbox(), None, lambda *_: None, cfg)
    runner = SimpleNamespace(
        config=cfg,
        key={},
        client=SimpleNamespace(generate=generate),
        emit=lambda k, v: events.append((k, v)),
    )
    row = Trial(runner, b, strategy, 1, budget).run()
    return row, [json.loads(v["request_prompt"]) for k, v in events if k == "requests"]


def test_feedback_and_limits():
    r, p = example("S6", [["30", "30", "bad"], ["20", "80", "99"]], 6, max_iterations=2)
    assert len(p) == 2 and not p[0]["previous_tests"]
    feedback = p[1]["previous_tests"]
    assert [f["status"] for f in feedback] == ["valid", "duplicate", "invalid"]
    assert len(feedback[0]["results"]) == 3
    assert feedback[0]["results"]["original"]["output"] == "IN"
    assert r["additional_killed"] == 2 and r["remaining_mutants"] == 0
    assert r["initial_mutation_score"] == pytest.approx(100 / 3)
    assert r["final_mutation_score"] == 100 and r[
        "detected_per_1000_tokens"
    ] == pytest.approx(2000 / 120)
    assert r["executions"] == 9 and r["proposed_tests"] == 6


def test_hybrid_uses_only_remaining_and_charges_both_phases():
    r, p = example("S7", [["80", "81"]], 3, max_requests=1)
    assert len(p) == 1 and p[0]["distinguishing_condition"] == "x == 80"
    assert r["local_proposals"] == 1 and r["local_executions"] == 3
    assert (
        r["executions"] == 5
        and r["duplicate_tests"] == 1
        and r["additional_killed"] == 2
    )
    assert r["llm_requests"] == 1
    r, p = example("S7", [])
    assert not p and r["additional_killed"] == 2


def test_full_test_execution_reservation():
    r, _ = example("S5", [], 8, max_executions=3)
    assert r["executions"] == 3 and r["unexecuted_tests"] > 0
    assert r["valid_tests"] + r["duplicate_tests"] + r["invalid_tests"] == 8
    assert r["llm_requests"] == 0 and r["detected_per_1000_tokens"] is None


def test_aggregates_and_sample_sd():
    rows = []
    for p, n, hits in [("A", 1, [0, 1]), ("B", 9, [0, 0])]:
        for i, k in enumerate(hits):
            rows.append(
                dict(
                    program_id=p,
                    strategy="S5",
                    repeat=i,
                    budget=2,
                    complete=True,
                    denominator=n,
                    killed_initial=0,
                    killed_final=k,
                    initial_mutation_score=0,
                    final_mutation_score=100 * k / n,
                )
            )
    summary, stats = aggregate(pd.DataFrame(rows))
    assert summary.ms_sd.iloc[0] == pytest.approx(50 * 2**0.5)
    assert stats.macro_ms.iloc[0] == 25 and stats.pooled_ms.iloc[0] == 5


def test_mutations_without_dcmf():
    kinds = set()
    for path in (ROOT / "benchmarks").glob("*/program.cpp"):
        for m in extended_mutants(path):
            kinds.add(m.mutation_type)
            if m.mutation_type in ("arithmetic", "inversion", "constant"):
                assert build_context(m).distinguishing_condition is None
    assert {
        "arithmetic",
        "constant",
        "inversion",
        "logical",
        "relational_boundary",
        "loop",
    } <= kinds


def test_exhaustion_only_proves_after_entire_domain():
    class Domain:
        metadata = dict(program_id="example", input_ranges=[{"min": 0, "max": 2}])

        def oracle(self, x):
            return x

        def evaluate(self, m, x, expected, record):
            return "killed" if x == m else "survived"

    check = Benchmark.check_equivalence
    assert check(Domain(), "4\n", 2, None) == "unknown"
    assert check(Domain(), "2\n", 3, None) == "refuted"
    assert check(Domain(), "4\n", 3, None) == "exhaustive"


def test_profiles():
    for name in ["smoke", "pilot", "experiment", "default"]:
        assert not load_config(ROOT / f"configs/{name}.yaml").advanced
    for name, n in [("main", 3), ("extended", 10)]:
        cfg = load_config(ROOT / f"configs/{name}.yaml")
        assert (
            len(cfg.benchmark_ids) == 20
            and len(cfg.strategies) == 8
            and cfg.repeats == n
        )
    with pytest.raises(ValueError):
        ExperimentConfig(budgets=[2, 2])


def test_reviewed_conditions_fail_closed():
    from dcmf.differential import analysis

    m = extended_mutants(ROOT / "benchmarks/interval/program.cpp")[0]
    meta = {"input_ranges": []}
    assert analysis(m, meta)["propagation_condition"] == "x <= 80"
    m.source_code += "\n// revision"
    assert analysis(m, meta)["propagation_condition"] is None


def test_curve_uses_new_kills_only(tmp_path):
    from dcmf.analysis_report import score_curve

    frame = pd.DataFrame(
        [
            dict(
                budget=3,
                program_id="x",
                strategy="S6",
                repeat=1,
                initial_mutation_score=25,
                killed_initial=1,
                denominator=4,
            )
        ]
    )
    events = [
        dict(
            budget=3,
            program_id="x",
            strategy="S6",
            repeat=1,
            proposal=i,
            additional_killed=n,
        )
        for i, n in enumerate([0, 2, 2], 1)
    ]
    (tmp_path / "generated_tests.jsonl").write_text("\n".join(map(json.dumps, events)))
    assert score_curve(tmp_path, frame).mean_ms.tolist() == [25, 25, 75, 75]
