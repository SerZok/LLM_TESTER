"""Reproduce the pooled and paired comparisons for the five-strategy pilot."""

import sys
from pathlib import Path
import pandas as pd
from audit import audit


def compare(root):
    audit(root)
    data = pd.read_csv(root / "metrics.csv")
    data["tokens"] = data.prompt_eval_count + data.eval_count
    executions = pd.read_json(root / "evaluations.jsonl", lines=True)
    killed = executions[executions.outcome == "killed"]
    aggregate = data.groupby("strategy").agg(
        mean_initial=("initial_mutation_score", "mean"),
        mean_final=("final_mutation_score", "mean"),
        mean_delta=("delta_mutation_score", "mean"),
        detections=("additional_killed", "sum"),
        valid=("valid_tests", "sum"),
        invalid=("invalid_tests", "sum"),
        duplicates=("duplicate_tests", "sum"),
        requests=("llm_requests", "sum"),
        input_tokens=("prompt_eval_count", "sum"),
        output_tokens=("eval_count", "sum"),
        generation_seconds=("generation_seconds", "sum"),
        total_seconds=("total_seconds", "sum"),
    )
    aggregate["unique_mutants"] = (
        killed.groupby("strategy")
        .mutant_id.nunique()
        .reindex(aggregate.index, fill_value=0)
    )
    tokens = data.groupby("strategy").tokens.sum()
    aggregate["per_1000_tokens"] = (
        aggregate.detections * 1000 / tokens.where(tokens > 0)
    )
    aggregate.to_csv(root / "comparison.csv")
    print(aggregate.round(4).to_string())
    pairs = data.pivot(
        index=["program_id", "repeat"], columns="strategy", values="additional_killed"
    )
    for a, b in [("S3", "S2"), ("S3", "S4")]:
        diff = pairs[a] - pairs[b]
        pairs[f"{a}_minus_{b}"] = diff
        print(
            a,
            b,
            "wins/ties/losses",
            int((diff > 0).sum()),
            int((diff == 0).sum()),
            int((diff < 0).sum()),
        )
    pairs.to_csv(root / "pairs.csv")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    compare(Path(sys.argv[1]))
