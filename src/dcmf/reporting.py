from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt


def generate_report(run_dir: str | Path) -> None:
    run_dir = Path(run_dir)
    figures = run_dir / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    metrics_path = run_dir / "metrics.csv"
    if not metrics_path.exists():
        return
    frame = pd.read_csv(metrics_path)
    if frame.empty:
        return
    numeric_group = ["strategy", "program_id", "initial_mutation_score", "final_mutation_score",
                     "delta_mutation_score", "prompt_eval_count", "eval_count"]
    for column in numeric_group:
        if column not in frame.columns:
            frame[column] = 0 if column not in ("strategy", "program_id") else ""
    grouped = frame.groupby(["program_id", "strategy"], as_index=False).agg({
        "final_mutation_score": "mean",
        "delta_mutation_score": "mean",
        "prompt_eval_count": "sum",
        "eval_count": "sum",
    })
    plt.figure(figsize=(9, 5))
    pivot = grouped.pivot(index="program_id", columns="strategy", values="final_mutation_score")
    pivot.plot(kind="bar", ax=plt.gca())
    plt.ylabel("Final Mutation Score (%)")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(figures / "mutation_score.png", dpi=300)
    plt.savefig(figures / "mutation_score.svg")
    plt.close()

    summary = {
        "rows": len(frame),
        "strategies": sorted(frame["strategy"].dropna().unique().tolist()),
        "programs": sorted(frame["program_id"].dropna().unique().tolist()),
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report_path = run_dir / "report.md"
    report_path.write_text(
        "# Отчёт экспериментального запуска\n\n"
        f"- Стратегии: {', '.join(summary['strategies'])}\n"
        f"- Программы: {', '.join(summary['programs'])}\n"
        "- Сводка основана только на сохранённых фактических измерениях.\n"
        "- Малый размер выборки не позволяет делать выводы о статистической значимости.\n",
        encoding="utf-8",
    )
