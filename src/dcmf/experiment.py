from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import yaml

from .config import ExperimentConfig
from .differential import build_context
from .domains import normalize
from .evaluator import Benchmark
from .metrics import mutation_score
from .ollama_client import OllamaClient, OllamaError
from .prompts import prompt_for_strategy
from .reporting import generate_report
from .sandbox import CppSandbox
from .strategies import deterministic_tests
from .trial import Trial


def command(*args):
    try:
        return subprocess.check_output(
            args, timeout=5, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def write_json(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


class ExperimentRunner:
    def __init__(self, config: ExperimentConfig, workspace: Path, resume_dir=None):
        self.config = config
        self.workspace = workspace
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        self.run_dir = (
            Path(resume_dir)
            if resume_dir
            else workspace / "results" / f"{timestamp}_{config.run_name}"
        )
        self.resume = bool(resume_dir)
        self.client = OllamaClient(config.ollama)
        self.sandbox = CppSandbox(config.sandbox)

    def environment(self):
        cpu = (
            next(
                (
                    x.split(":")[-1].strip()
                    for x in Path("/proc/cpuinfo")
                    .read_text(encoding="utf-8")
                    .splitlines()
                    if "model name" in x
                ),
                platform.processor(),
            )
            if Path("/proc/cpuinfo").exists()
            else platform.processor()
        )
        cfg = self.config.ollama
        env = {
            "os": platform.platform(),
            "cpu": cpu,
            "logical_cpus": os.cpu_count(),
            "memory_bytes": os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
            if hasattr(os, "sysconf")
            else None,
            "gpu": command("nvidia-smi", "--query-gpu=name", "--format=csv,noheader"),
            "python": sys.version,
            "docker": command("docker", "--version"),
            "model_parameters": cfg.model_dump(),
            "git_commit": command("git", "rev-parse", "HEAD"),
            "date": datetime.now(UTC).isoformat(),
            **self.sandbox.info,
        }
        for key in ["cpu.max", "memory.max"]:
            path = Path("/sys/fs/cgroup") / key
            if path.exists():
                env[key] = path.read_text(encoding="utf-8").strip()
        if any(s not in ("S4", "S5") for s in self.config.strategies):
            tags = self.client.check()["models"]
            env["model"] = next(
                (m for m in tags if m["name"] in (cfg.model, cfg.model + ":latest")),
                None,
            )
            if not env["model"]:
                raise RuntimeError(f"Missing Ollama model {cfg.model}")
            with urllib.request.urlopen(
                cfg.host.rstrip("/") + "/api/version", timeout=5
            ) as response:
                env["ollama"] = json.load(response)
        return env

    def emit(self, kind, data):
        with (self.run_dir / (kind + ".jsonl")).open("a", encoding="utf-8") as f:
            print(json.dumps({**self.key, **data}, ensure_ascii=False), file=f)

    def generate(self, b, strategy, repeat):
        cfg = self.config
        budget = cfg.max_generated_tests
        counts = Counter()
        candidates = []
        if strategy == "S4":
            return deterministic_tests(b.metadata, b.source)[:budget], counts
        targets = b.targets[: min(cfg.max_requests, budget)]
        for idx, m in enumerate(targets):
            quota = budget // len(targets) + int(idx < budget % len(targets))
            seed = cfg.ollama.seed + (repeat - 1) * cfg.max_requests + idx
            prompt = prompt_for_strategy(
                strategy, b.spec, b.source, b.initial, m, build_context(m)
            )
            payload = json.loads(prompt)
            payload["rules"].append(f"Propose {quota} distinct new test cases.")
            if cfg.ollama.enforce_quota:
                payload["rules"].append(
                    "Exclude every input from initial_tests. Try to reveal observable changes in output under mutations."
                )
            prompt = json.dumps(payload, ensure_ascii=False)
            req = {
                "mutant_id": m.mutant_id,
                "request_prompt": prompt,
                "seed": seed,
                "quota": quota,
            }
            counts["llm_requests"] += 1
            try:
                tests, usage, info = self.client.generate(prompt, seed, quota)
            except OllamaError as exc:
                self.emit("requests", {**req, "error": str(exc)})
                counts["request_errors"] += 1
                continue
            self.emit("requests", {**req, **info, "usage": usage.model_dump()})
            if usage.prompt_eval_count is None or usage.eval_count is None:
                counts["missing_usage"] += 1
            counts.update(
                {k: v for k, v in usage.model_dump().items() if v is not None}
            )
            counts["malformed_responses"] += int(info["malformed"])
            candidates.extend(tests[:quota])
        return candidates, counts

    def trial(self, b, strategy, repeat):
        started = time.monotonic()
        candidates, counts = self.generate(b, strategy, repeat)
        generation = time.monotonic() - started
        seen = set(b.inputs)
        killed = set()
        unresolved = set()
        for item in candidates:
            try:
                if not isinstance(item, dict) or set(item) != {"input"}:
                    raise ValueError("invalid test schema")
                text = normalize(b.metadata, item["input"])
                expected = b.oracle(text)
            except (ValueError, TypeError):
                status = "invalid"
            else:
                status = "duplicate" if text in seen else "valid"
                seen.add(text)
            self.emit("generated_tests", {"candidate": item, "status": status})
            counts[status + "_tests"] += 1
            if status != "valid":
                continue
            b.evaluate(None, text, expected, self.emit)
            for m in b.survivors:
                if m.mutant_id in killed:
                    continue
                outcome = b.evaluate(m, text, expected, self.emit)
                if outcome == "killed":
                    killed.add(m.mutant_id)
                elif outcome != "survived":
                    unresolved.add(m.mutant_id)
                    counts[outcome] += 1
        initial = mutation_score(b.killed, b.denominator)
        final = mutation_score(b.killed + len(killed), b.denominator)
        tokens = counts["prompt_eval_count"] + counts["eval_count"]
        errors = counts["request_errors"] + len(unresolved - killed)
        fields = "valid_tests invalid_tests duplicate_tests llm_requests request_errors missing_usage malformed_responses prompt_eval_count eval_count prompt_eval_duration eval_duration total_duration load_duration timeout infrastructure_error compilation_error runtime_error"
        return {
            **self.key,
            "complete": not errors,
            "denominator": b.denominator,
            "targets": len(b.targets),
            "initial_mutation_score": initial,
            "final_mutation_score": final,
            "delta_mutation_score": final - initial,
            "killed_initial": b.killed,
            "killed_final": b.killed + len(killed),
            "additional_killed": len(killed),
            **{key: counts[key] for key in fields.split()},
            **{
                "initial_" + key: b.errors.count(key)
                for key in (
                    "timeout",
                    "infrastructure_error",
                    "compilation_error",
                    "runtime_error",
                )
            },
            "generation_seconds": generation,
            "total_seconds": time.monotonic() - started,
            "unresolved_mutants": len(b.errors) + len(unresolved - killed),
            "detected_per_1000_tokens": len(killed) * 1000 / tokens
            if tokens and not counts["missing_usage"] and not errors
            else None,
        }

    def run(self):
        started = time.monotonic()
        root = self.run_dir
        cfg = self.config
        files = [
            root / (name + ".jsonl")
            for name in ("mutants", "requests", "generated_tests", "evaluations")
        ]
        state = root / "checkpoint.json"
        config_path = root / "config.yaml"
        env_path = root / "environment.json"
        benchmarks = self.workspace / "benchmarks"
        hashes = {
            str(p.relative_to(self.workspace)): hashlib.sha256(
                p.read_bytes()
            ).hexdigest()
            for folder in [
                self.workspace / "src/dcmf",
                *(benchmarks / p for p in cfg.benchmark_ids),
            ]
            for p in folder.iterdir()
            if p.is_file()
        }
        if self.resume:
            if (
                yaml.safe_load(config_path.read_text(encoding="utf-8"))
                != cfg.model_dump()
            ):
                raise ValueError("resume configuration mismatch")
        else:
            root.mkdir(parents=True)
            config_path.write_text(yaml.safe_dump(cfg.model_dump(), sort_keys=False))
            for path in files:
                path.touch()
        rows = []
        with self.sandbox:
            env = {**self.environment(), "hashes": hashes}
            if self.resume:
                old = json.loads(env_path.read_text(encoding="utf-8"))
                if any(
                    old.get(k) != env.get(k)
                    for k in ("hashes", "model", "image_id", "ollama")
                ):
                    raise ValueError("resume environment mismatch")
                env = old
                checkpoint = json.loads(state.read_text(encoding="utf-8"))
                rows = checkpoint["rows"]
                for path, size in zip(files, checkpoint["sizes"], strict=True):
                    if path.stat().st_size < size:
                        raise ValueError("truncated journal")
                    with path.open("rb+") as f:
                        f.truncate(size)
            else:
                write_json(env_path, env)

            def save():
                write_json(
                    state, {"rows": rows, "sizes": [p.stat().st_size for p in files]}
                )
                if rows:
                    with (root / "metrics.csv").open("w", newline="") as f:
                        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                        writer.writeheader()
                        writer.writerows(rows)

            save()
            budgets = cfg.budgets or [cfg.max_generated_tests]
            for program in cfg.benchmark_ids:
                self.key = {"program_id": program, "strategy": "initial", "repeat": 0}
                existing = [r for r in rows if r["program_id"] == program]
                if len(existing) == cfg.repeats * len(cfg.strategies) * len(budgets):
                    continue
                b = Benchmark(
                    benchmarks / program,
                    self.sandbox,
                    cfg.target_mutant_limit,
                    (lambda *_: None) if existing else self.emit,
                    config=cfg,
                )
                if existing and (
                    b.denominator != existing[0]["denominator"]
                    or b.killed != existing[0]["killed_initial"]
                ):
                    raise ValueError("baseline changed")
                if existing and cfg.advanced:
                    with files[0].open(encoding="utf-8") as stream:
                        records = [json.loads(line) for line in stream]
                    saved = {
                        r["mutant_id"]: r["status"]
                        for r in records
                        if r["program_id"] == program
                    }
                    if saved != b.baseline:
                        raise ValueError("mutant statuses changed")
                for budget in budgets:
                    for repeat in range(1, cfg.repeats + 1):
                        for strategy in cfg.strategies:
                            self.key = {
                                "program_id": program,
                                "strategy": strategy,
                                "repeat": repeat,
                            }
                            if cfg.advanced:
                                self.key["budget"] = budget
                            if any(
                                all(r[k] == v for k, v in self.key.items())
                                for r in existing
                            ):
                                continue
                            row = (
                                Trial(self, b, strategy, repeat, budget).run()
                                if cfg.advanced
                                else self.trial(b, strategy, repeat)
                            )
                            rows.append(row)
                            save()
                            print(
                                program,
                                budget,
                                repeat,
                                strategy,
                                row["additional_killed"],
                                round(row["total_seconds"], 2),
                                flush=True,
                            )
        env["experiment_seconds"] = (
            env.get("experiment_seconds", 0) + time.monotonic() - started
        )
        write_json(env_path, env)
        generate_report(root)
        if any(not r["complete"] for r in rows):
            raise RuntimeError(f"Incomplete trials: see {root}")
        return root
