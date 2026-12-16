"""Cross-check a complete S0–S4 run against the raw journals (no Ollama needed)."""

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
import yaml


def audit(root):
    cfg = yaml.safe_load((root / "config.yaml").read_text())
    with (root / "metrics.csv").open() as f:
        rows = list(csv.DictReader(f))

    def journal(name):
        grouped = defaultdict(list)
        for line in (root / (name + ".jsonl")).read_text().splitlines():
            item = json.loads(line)
            grouped[item["program_id"], item["repeat"], item["strategy"]].append(item)
        return grouped

    mutants = journal("mutants")
    requests = journal("requests")
    tests = journal("generated_tests")
    executions = journal("evaluations")
    required = {
        (p, i, s)
        for p in cfg["benchmark_ids"]
        for i in range(1, cfg["repeats"] + 1)
        for s in cfg["strategies"]
    }
    assert len(rows) == len(required)
    for r in rows:
        p, i, s = r["program_id"], int(r["repeat"]), r["strategy"]
        key = (p, i, s)
        required.remove(key)
        assert r["complete"] == "True", key
        initial = mutants[p, 0, "initial"]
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
        assert sum(counts.values()) <= cfg["max_generated_tests"]
        for label in ["valid", "invalid", "duplicate"]:
            assert counts[label] == int(r[label + "_tests"]), key
        assert counts["valid"] == sum(
            e["mutant_id"] is None and e["outcome"] == "ok" for e in executions[key]
        ), key
        assert len(requests[key]) == int(r["llm_requests"]) <= cfg["max_requests"]
        if s == "S4":
            assert not requests[key] and not r["detected_per_1000_tokens"]
            continue

        def plan(strategy):
            return [
                (q["mutant_id"], q["seed"], q["quota"])
                for q in requests[p, i, strategy]
            ]

        assert plan(s) == plan("S0"), key
        assert all(q["mutant_id"] in survived for q in requests[key])
        for column in ["prompt_eval_count", "eval_count"]:
            assert int(r[column]) == sum(q["usage"][column] for q in requests[key]), key
        if s == "S3":
            for left, right in zip(requests[p, i, "S2"], requests[key], strict=True):
                payload = json.loads(right["request_prompt"])
                assert payload.pop("distinguishing_condition")
                assert payload == json.loads(left["request_prompt"]), key
    assert not required
    for ext in ["png", "svg"]:
        assert len(list((root / "figures").glob("*." + ext))) == 6
    print(root, len(rows), "trials verified")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    for arg in sys.argv[1:]:
        audit(Path(arg))
