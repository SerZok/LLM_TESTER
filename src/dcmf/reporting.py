from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def generate_report(run_dir):
    root = Path(run_dir)
    figures = root / "figures"
    figures.mkdir(exist_ok=True)
    data = pd.read_csv(root / "metrics.csv")
    if "budget" in data.columns:
        from .analysis_report import report

        return report(root, data)
    frame = data[data.complete].copy()
    frame["tokens"] = frame.prompt_eval_count + frame.eval_count
    frame.loc[frame.missing_usage > 0, "tokens"] = float("nan")
    grouped = frame.groupby(["program_id", "strategy"])
    summary = grouped.mean(numeric_only=True).drop(columns=["repeat", "complete"])
    summary["repeats"] = grouped.size()
    summary.to_csv(root / "summary.csv")
    summary.reset_index().to_json(root / "summary.json", orient="records", indent=2)
    plots = [
        ("mutation_score", "final_mutation_score", "Итоговый MS, %", None),
        ("delta", "delta_mutation_score", "Прирост MS, п. п.", None),
        ("tokens", "tokens", "Входные и выходные токены", None),
        ("time", "total_seconds", "Время стратегии, с", None),
        ("s2_s3", "delta_mutation_score", "S2 и S3 · прирост MS, п. п.", ["S2", "S3"]),
        ("s3_s4", "delta_mutation_score", "S3 и S4 · прирост MS, п. п.", ["S3", "S4"]),
    ]
    lines = [
        "# Отчёт запуска",
        "",
        "Средние по завершённым повторам. Незавершённых строк — "
        + str(len(data) - len(frame))
        + ".",
        "",
        "|Программа|Стратегия|n|MS до, %|MS после, %|Δ, п. п.|Токены|Время, с|",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for (p, s), r in summary.iterrows():
        lines.append(
            f"|{p}|{s}|{r.repeats:.0f}|{r.initial_mutation_score:.2f}|{r.final_mutation_score:.2f}|{r.delta_mutation_score:.2f}|{r.tokens:.1f}|{r.total_seconds:.2f}|"
        )
    lines += [
        "",
        "Небольшая выборка допускает только описательное сравнение. Для S4 эффективность на токен не определена.",
        "",
    ]
    for name, col, title, pair in plots:
        fig, ax = plt.subplots(figsize=(9, 4.5), layout="constrained")
        if not summary.empty and (not pair or set(pair) <= set(frame.strategy)):
            wide = summary[col].unstack()
            wide = wide[pair] if pair else wide
            wide.plot.bar(ax=ax, rot=0, color=[f"C{s[1]}" for s in wide.columns])
            ax.legend(title=None, ncol=len(wide.columns))
            ax.set_xlabel("")
            ax.set_ylim(bottom=0, top=max(1, wide.max().max() * 1.25))
            ax.grid(axis="y", alpha=0.2)
            ax.set_axisbelow(True)
        else:
            ax.text(0.5, 0.5, "Недостаточно данных", ha="center")
        ax.set_title(title)
        for ext in ["png", "svg"]:
            fig.savefig(figures / f"{name}.{ext}", dpi=160)
        plt.close(fig)
        lines.append(f"![{title}](figures/{name}.png)\n")
    (root / "report.md").write_text("\n".join(lines), encoding="utf-8")
