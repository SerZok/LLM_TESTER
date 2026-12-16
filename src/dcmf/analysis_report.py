"""Aggregates for the budgeted protocol. Preserve the legacy report separately."""

import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml


def aggregate(data):
    groups = ["budget", "strategy"]
    by_program = data.groupby([*groups, "program_id"])
    summary = by_program.mean(numeric_only=True).drop(columns=["repeat", "complete"])
    summary["repeats"] = by_program.size()
    summary["ms_sd"] = by_program.final_mutation_score.std()
    macro = summary.groupby(groups).mean()
    macro["macro_ms"] = macro.final_mutation_score
    totals = summary.groupby(groups)[
        ["killed_final", "killed_initial", "denominator"]
    ].sum()
    macro["pooled_ms"] = 100 * totals.killed_final / totals.denominator
    macro["macro_initial"] = macro.initial_mutation_score
    macro["pooled_initial"] = 100 * totals.killed_initial / totals.denominator
    macro["programs"] = summary.groupby(groups).size()
    return summary.reset_index(), macro.reset_index()


def export(root, name, frame):
    frame.to_csv(root / f"{name}.csv", index=False)
    frame.to_json(root / f"{name}.json", orient="records", indent=2, force_ascii=False)


def mutation_table(root, frame):
    counts = defaultdict(Counter)
    types = {}
    with (root / "mutants.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            m = json.loads(line)
            if m["status"] in ("killed", "survived"):
                kind = m["mutation_type"]
                counts[m["program_id"]][kind] += 1
                types[m["mutant_id"]] = (kind, m["status"])
    hits = defaultdict(set)
    with (root / "evaluations.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            e = json.loads(line)
            if e["strategy"] != "initial" and e["outcome"] == "killed":
                hits[e["budget"], e["program_id"], e["strategy"], e["repeat"]].add(
                    e["mutant_id"]
                )
    rows = []
    for r in frame.itertuples():
        key = (r.budget, r.program_id, r.strategy, r.repeat)
        extra = Counter(types[mid][0] for mid in hits[key])
        for kind, n in counts[r.program_id].items():
            rows.append([*key, kind, n, extra[kind]])
    result = pd.DataFrame(
        rows,
        columns=[
            "budget",
            "program_id",
            "strategy",
            "repeat",
            "mutation_type",
            "denominator",
            "additional_killed",
        ],
    )
    # The denominator for this plot is all initially evaluable mutants of the type.
    total = result.groupby(["budget", "strategy", "mutation_type"], as_index=False)[
        ["additional_killed", "denominator"]
    ].sum()
    total["gain"] = 100 * total.additional_killed / total.denominator
    return total


def score_curve(root, frame):
    """Use every measured prefix, never extrapolate past the actual stop."""
    trials = {
        (r.budget, r.program_id, r.strategy, r.repeat): r for r in frame.itertuples()
    }
    points = [(*k, 0, r.initial_mutation_score) for k, r in trials.items()]
    with (root / "generated_tests.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            key = tuple(
                event[c] for c in ("budget", "program_id", "strategy", "repeat")
            )
            if key not in trials:
                continue
            r = trials[key]
            score = (
                100 * (r.killed_initial + event["additional_killed"]) / r.denominator
            )
            points.append((*key, event["proposal"], score))
    raw = pd.DataFrame(
        points,
        columns=["budget", "program_id", "strategy", "repeat", "proposed_tests", "ms"],
    )
    return raw.groupby(["budget", "proposed_tests", "strategy"], as_index=False).agg(
        mean_ms=("ms", "mean"), observations=("ms", "size")
    )


def render(root, name, title, wide, lines=False):
    fig, ax = plt.subplots(
        figsize=(max(9, len(wide) * 0.65), 5.2), layout="constrained"
    )
    if wide.empty or wide.isna().all().all():
        ax.text(0.5, 0.5, "Недостаточно завершённых наблюдений", ha="center")
    else:
        wide = wide.astype(float)
        options = dict(
            ax=ax,
            rot=35 if len(wide) > 5 or any(len(str(k)) > 9 for k in wide.index) else 0,
        )
        if lines:
            wide.plot(marker="o", **options)
        else:
            wide.plot.bar(**options)
        ax.set_ylim(bottom=0, top=max(1, wide.max().max() * 1.16))
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.22 if len(wide) < 6 else -0.35),
            ncol=min(8, len(wide.columns)),
        )
        ax.grid(axis="y", alpha=0.22)
        ax.set_axisbelow(True)
    ax.set_xlabel("")
    ax.set_title(title)
    for ext in ("svg", "png"):
        fig.savefig(root / "figures" / f"{name}.{ext}", dpi=155)
    plt.close(fig)


def report(root, data):
    root = Path(root)
    cfg = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))
    env = json.loads((root / "environment.json").read_text(encoding="utf-8"))
    data.to_json(root / "metrics.json", orient="records", indent=2)
    frame = data[data.complete].copy()
    frame["tokens"] = frame.prompt_eval_count + frame.eval_count
    frame.loc[frame.missing_usage > 0, "tokens"] = float("nan")
    summary, overall = aggregate(frame)
    export(root, "summary", summary)
    export(root, "overall", overall)
    by_type = mutation_table(root, frame)
    export(root, "mutation_types", by_type)
    levels = frame.groupby(
        ["budget", "complexity", "strategy"], as_index=False
    ).final_mutation_score.mean()
    export(root, "complexity", levels)
    lines = [
        "# Сравнение стратегий генерации",
        "",
        f"Профиль **{cfg['run_name']}**. Программ — {len(cfg['benchmark_ids'])}, повторов — {cfg['repeats']}. "
        f"Завершено {len(frame)} из {len(data)} записанных испытаний.",
        f"Модель {cfg['ollama']['model']}, температура {cfg['ollama']['temperature']}, базовый seed {cfg['ollama']['seed']}. "
        f"Лимит запросов — {cfg['max_requests']}. Лимит итераций S6 — {cfg['max_iterations']}. "
        f"Лимит запусков C++ — {cfg['max_executions'] or 'без ограничения'}.",
        f"Ревизия {env.get('git_commit')}. Версия Ollama {env.get('ollama', {}).get('version', '—')}.",
        "",
        "В среднее MS каждая программа входит с одинаковым весом. Общий MS взвешен по числу учитываемых мутантов программы. "
        "Сначала усреднены завершённые повторы каждой программы. Прирост приведён для среднего MS. "
        "Выборочное стандартное отклонение вычисляется внутри каждой программы при двух и более повторах.",
        "",
        "|Бюджет|Стратегия|Программ|MS до, %|Среднее MS, %|Общий MS, %|Прирост, п. п.|Среднее время, с|",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in overall.itertuples():
        lines.append(
            f"|{r.budget}|{r.strategy}|{r.programs}|{r.macro_initial:.2f}|{r.macro_ms:.2f}|{r.pooled_ms:.2f}|{r.delta_mutation_score:.2f}|{r.total_seconds:.2f}|"
        )
    lines += [
        "",
        f"Ошибок в строках метрик — {data.errors.sum()}. Исходные ошибки повторяются во всех строках данной программы. "
        "Незавершённые испытания исключены из агрегатов. Сводные затраты приведены в расчёте на испытание.",
        "",
        "[Подробные метрики](metrics.csv) · [Сводка](summary.csv) · [Мутации](mutation_types.csv)",
        "",
    ]

    def plot(name, title, wide, line=False):
        render(root, name, title, wide, line)
        lines.append(f"![{title}](figures/{name}.png)\n")

    def table(frame, col, axis="budget"):
        return frame.pivot(index=axis, columns="strategy", values=col)

    plot(
        "mutation_score",
        "Средний итоговый MS, % · бюджет входов",
        table(overall, "macro_ms"),
    )
    plot(
        "delta",
        "Прирост среднего MS, п. п. · бюджет входов",
        table(overall, "delta_mutation_score"),
    )
    plot(
        "programs",
        "Итоговый MS, % · бюджет и программа",
        table(summary, "final_mutation_score", ["budget", "program_id"]),
    )
    plot(
        "complexity",
        "Итоговый MS, % · бюджет и сложность",
        table(levels, "final_mutation_score", ["budget", "complexity"]),
    )
    plot(
        "mutations",
        "Прирост MS по типам мутаций, п. п. · бюджет и тип",
        table(by_type, "gain", ["budget", "mutation_type"]),
    )
    quality = overall.set_index(["budget", "strategy"])[
        ["valid_tests", "duplicate_tests", "invalid_tests"]
    ]
    quality.columns = ["Новые", "Повторные", "Недопустимые"]
    plot("quality", "Среднее число предложений · бюджет и стратегия", quality)
    plot("tokens", "Токены на испытание · бюджет входов", table(overall, "tokens"))
    plot("time", "Время испытания, с · бюджет входов", table(overall, "total_seconds"))
    curve = score_curve(root, frame)
    export(root, "curve", curve)
    wide = curve.pivot(
        index="proposed_tests", columns=["strategy", "budget"], values="mean_ms"
    )
    wide.columns = [f"{strategy} · {budget}" for strategy, budget in wide.columns]
    plot(
        "curve",
        "Средний MS, % после каждого предложения · стратегия и бюджет",
        wide,
        True,
    )
    plot(
        "spread",
        "Стандартное отклонение MS, п. п. · бюджет и программа",
        table(summary, "ms_sd", ["budget", "program_id"]),
    )
    for a, b in [("S3", "S6"), ("S4", "S7")]:
        pairs = frame[frame.strategy.isin([a, b])].pivot(
            index=["budget", "program_id", "repeat"],
            columns="strategy",
            values="final_mutation_score",
        )
        pairs = pairs.reindex(columns=[a, b]).dropna()
        export(root, (a + "_" + b).lower(), pairs.reset_index())
        plot(
            (a + "_" + b).lower(),
            f"{a} и {b} · средний MS на общих повторах, %",
            pairs.groupby(level=[0, 1]).mean(),
        )
    lines += [
        "Кривая MS учитывает все предложения, включая ошибочные и повторные. В каждой точке участвуют только дошедшие до неё испытания. Число наблюдений указано в curve.csv. "
        "При одном повторе разброс не определён. Сопоставление стратегий носит описательный характер."
    ]
    (root / "report.md").write_text("\n".join(lines), encoding="utf-8")
