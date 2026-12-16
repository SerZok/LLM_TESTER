"""Cross-check a complete legacy or budgeted run against the raw journals (no Ollama needed)."""

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml


def audit(root):
    cfg = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))
    with (root / "metrics.csv").open() as f:
        rows = list(csv.DictReader(f))

    advanced = "budget" in rows[0]
    budgets = (cfg.get("budgets") or [cfg["max_generated_tests"]]) if advanced else [0]

    def journal(name):
        grouped = defaultdict(list)
        for line in (root / (name + ".jsonl")).read_text(encoding="utf-8").splitlines():
            item = json.loads(line)
            grouped[
                item["program_id"],
                item["repeat"],
                item["strategy"],
                item.get("budget", 0),
            ].append(item)
        return grouped

    mutants = journal("mutants")
    requests = journal("requests")
    tests = journal("generated_tests")
    executions = journal("evaluations")
    required = {
        (p, i, s, budget)
        for budget in budgets
        for p in cfg["benchmark_ids"]
        for i in range(1, cfg["repeats"] + 1)
        for s in cfg["strategies"]
    }
    assert len(rows) == len(required)
    for r in rows:
        p, i, s = r["program_id"], int(r["repeat"]), r["strategy"]
        budget = int(r.get("budget", 0))
        key = (p, i, s, budget)
        required.remove(key)
        assert r["complete"] == "True", key
        initial = mutants[p, 0, "initial", 0]
        killed = {m["mutant_id"] for m in initial if m["status"] == "killed"}
        survived = {m["mutant_id"] for m in initial if m["status"] == "survived"}
        denominator = len(killed | survived)
        assert denominator == int(r["denominator"]) and len(killed) == int(
            r["killed_initial"]
        ), key
        extra = {e["mutant_id"] for e in executions[key] if e["outcome"] == "killed"}
        assert extra <= survived and len(extra) == int(r["additional_killed"]), key
        for column, n in [
            ("initial", len(killed)),
            ("final", len(killed) + len(extra)),
            ("delta", len(extra)),
        ]:
            assert math.isclose(
                float(r[column + "_mutation_score"]),
                100 * n / denominator,
                abs_tol=1e-8,
            ), key
        counts = Counter(t["status"] for t in tests[key])
        assert sum(counts.values()) <= (budget or cfg["max_generated_tests"])
        if advanced:
            assert len(tests[key]) == int(r["proposed_tests"])
            assert len(executions[key]) == int(r["executions"])
            assert (
                not cfg["max_executions"]
                or len(executions[key]) <= cfg["max_executions"]
            )
            assert len(survived - extra) == int(r["remaining_mutants"])
            assert len(initial) == int(r["total_mutants"])
            if s == "S6":
                assert len(requests[key]) <= cfg["max_iterations"]
                for q in requests[key]:
                    history = json.loads(q["request_prompt"])["previous_tests"]
                    assert all(
                        record["status"] == t["status"]
                        and record["candidate"] == t["candidate"]
                        for record, t in zip(history, tests[key])
                    )
            if s == "S7":
                found = {
                    e["mutant_id"]
                    for e in executions[key]
                    if e["stage"] == "boundary" and e["outcome"] == "killed"
                }
                assert all(q["mutant_id"] not in found for q in requests[key])
                assert sum(e["stage"] == "boundary" for e in executions[key]) == int(
                    r["local_executions"]
                )

        for label in ["valid", "invalid", "duplicate"]:
            assert counts[label] == int(r[label + "_tests"]), key
        assert counts["valid"] - int(r.get("unexecuted_tests", 0)) == sum(
            e["mutant_id"] is None and e["outcome"] == "ok" for e in executions[key]
        ), key
        assert len(requests[key]) == int(r["llm_requests"]) <= cfg["max_requests"]
        if s in ("S4", "S5"):
            assert not requests[key] and not r["detected_per_1000_tokens"]
            continue

        def plan(strategy):
            return [
                (q["mutant_id"], q["seed"], q["quota"])
                for q in requests[p, i, strategy, budget]
            ]

        if s in ("S1", "S2", "S3") and "S0" in cfg["strategies"]:
            assert (
                plan(s) == plan("S0")[: len(plan(s))]
                or plan("S0") == plan(s)[: len(plan("S0"))]
            ), key
        assert all(q["mutant_id"] in survived for q in requests[key])
        for column in ["prompt_eval_count", "eval_count"]:
            assert int(r[column]) == sum(q["usage"][column] for q in requests[key]), key
        if s == "S3" and "S2" in cfg["strategies"]:
            for left, right in zip(
                requests[p, i, "S2", budget], requests[key], strict=not advanced
            ):
                payload = json.loads(right["request_prompt"])
                assert payload.pop("distinguishing_condition")
                assert payload == json.loads(left["request_prompt"]), key
    assert not required
    for ext in ["png", "svg"]:
        assert len(list((root / "figures").glob("*." + ext))) == (12 if advanced else 6)
    print(root, len(rows), "trials verified")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    for arg in sys.argv[1:]:
        audit(Path(arg))
