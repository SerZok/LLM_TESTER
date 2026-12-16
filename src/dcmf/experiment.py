from __future__ import annotations

import csv
import json
import hashlib
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import yaml

from .config import ExperimentConfig
from .mutation import mutate_file
from .differential import build_context
from .sandbox import CppSandbox
from .oracle import load_oracle
from .evaluator import evaluate_mutant
from .ollama_client import OllamaClient, OllamaError
from .prompts import prompt_for_strategy
from .strategies import deterministic_tests
from .metrics import mutation_score, delta


def _git_commit(root: Path) -> str | None:
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root,
                                capture_output=True, text=True, check=False)
        return result.stdout.strip() or None
    except FileNotFoundError:
        return None


def _append_jsonl(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


class ExperimentRunner:
    def __init__(self, config: ExperimentConfig, workspace: Path, resume_dir: str | Path | None = None):
        self.config = config
        self.workspace = workspace
        self.root = workspace
        if resume_dir:
            self.run_dir = Path(resume_dir)
        else:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            self.run_dir = workspace / "results" / f"{timestamp}_{config.run_name}"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.client = OllamaClient(config.ollama)
        self.sandbox = CppSandbox(config.sandbox)

    def environment(self) -> dict:
        docker_version = None
        try:
            docker_version = subprocess.run(["docker", "--version"], capture_output=True,
                                            text=True, timeout=5).stdout.strip()
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
        ollama_version = None
        ollama = shutil.which("ollama")
        if ollama:
            try:
                ollama_version = subprocess.run([ollama, "--version"], capture_output=True,
                                                text=True, timeout=5).stdout.strip()
            except subprocess.TimeoutExpired:
                pass
        return {
            "os": platform.platform(),
            "cpu": platform.processor() or "unknown",
            "memory_bytes": None,
            "gpu": None,
            "python": sys.version,
            "compiler": "docker:gcc-13 or system g++/clang++",
            "docker": docker_version,
            "ollama": ollama_version,
            "model": self.config.ollama.model,
            "model_parameters": self.config.ollama.model_dump(),
            "date": datetime.now(timezone.utc).isoformat(),
            "git_commit": _git_commit(self.root),
        }

    def run(self) -> Path:
        (self.run_dir / "environment.json").write_text(
            json.dumps(self.environment(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        mutants_path = self.run_dir / "mutants.jsonl"
        requests_path = self.run_dir / "requests.jsonl"
        generated_path = self.run_dir / "generated_tests.jsonl"
        evaluations_path = self.run_dir / "evaluations.jsonl"
        metrics_path = self.run_dir / "metrics.csv"
        for path in (mutants_path, requests_path, generated_path, evaluations_path):
            path.touch(exist_ok=True)

        metric_fields = [
            "program_id", "strategy", "repeat", "initial_mutation_score",
            "final_mutation_score", "delta_mutation_score", "killed_initial",
            "killed_final", "additional_killed", "valid_tests", "invalid_tests",
            "duplicate_tests", "llm_requests", "prompt_eval_count", "eval_count",
            "prompt_eval_duration", "eval_duration", "total_duration",
                "load_duration", "generation_seconds", "unresolved_mutants",
                "detected_per_1000_tokens",
        ]
        rows: list[dict[str, Any]] = []
        if metrics_path.exists():
            with metrics_path.open("r", encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
        benchmarks = self.workspace / "benchmarks"
        for repeat in range(1, self.config.repeats + 1):
            for program_id in self.config.benchmark_ids:
                benchmark = benchmarks / program_id
                if not benchmark.exists():
                    raise RuntimeError(f"benchmark does not exist: {benchmark}")
                source_path = benchmark / "program.cpp"
                source = source_path.read_text(encoding="utf-8")
                specification = (benchmark / "specification.md").read_text(encoding="utf-8")
                initial_tests = json.loads((benchmark / "initial_tests.json").read_text(encoding="utf-8"))
                metadata = yaml.safe_load((benchmark / "metadata.yaml").read_text(encoding="utf-8"))
                oracle = load_oracle(benchmark / "oracle.py")

                mutants = mutate_file(source_path, program_id, self.config.target_mutant_limit)
                for mutant in mutants:
                    _append_jsonl(mutants_path, {
                        "mutant_id": mutant.mutant_id,
                        "program_id": mutant.program_id,
                        "source_line": mutant.source_line,
                        "position": mutant.position,
                        "original_operator": mutant.original_operator,
                        "mutated_operator": mutant.mutated_operator,
                        "original_expression": mutant.original_expression,
                        "mutated_expression": mutant.mutated_expression,
                        "status": mutant.status.value,
                    })

                initial_killed = 0
                initial_inputs = [item["input"] for item in initial_tests]
                for mutant in mutants:
                    evaluation = evaluate_mutant(mutant, source, self.sandbox, oracle, initial_inputs)
                    mutant.status = evaluation["status"]
                    if mutant.status.value == "killed":
                        initial_killed += 1

                denominator = sum(
                    mutant.status.value not in ("compilation_error", "unresolved")
                    for mutant in mutants
                )
                initial_score = mutation_score(initial_killed, denominator)
                for strategy in self.config.strategies:
                    marker = self.run_dir / f".done_{program_id}_{strategy}_{repeat}"
                    if marker.exists():
                        continue
                    generated: list[str] = []
                    llm_requests = 0
                    usage = {
                        "prompt_eval_count": 0, "eval_count": 0,
                        "prompt_eval_duration": 0, "eval_duration": 0,
                        "total_duration": 0, "load_duration": 0,
                    }
                    valid_tests = 0
                    invalid_tests = 0
                    duplicate_tests = 0
                    generation_started = time.monotonic()

                    if strategy == "S4":
                        candidate_tests = deterministic_tests(metadata)
                        generated.extend(item["input"] for item in candidate_tests)
                    else:
                        for mutant in mutants:
                            if llm_requests >= self.config.max_requests:
                                break
                            context = build_context(mutant)
                            prompt = prompt_for_strategy(
                                strategy, specification, source, initial_tests, mutant, context
                            )
                            llm_requests += 1
                            try:
                                tests, mutant_usage, info = self.client.generate(prompt)
                                _append_jsonl(requests_path, {
                                    "program_id": program_id,
                                    "strategy": strategy,
                                    "repeat": repeat,
                                    "mutant_id": mutant.mutant_id,
                                    "request_prompt": prompt,
                                    "raw_response": info["raw_response"],
                                    "attempt": info["attempt"],
                                    "duration_seconds": info["duration_seconds"],
                                    "usage": mutant_usage.model_dump(),
                                })
                                for key in usage:
                                    value = getattr(mutant_usage, key)
                                    if value is not None:
                                        usage[key] += value
                            except OllamaError as exc:
                                _append_jsonl(requests_path, {
                                    "program_id": program_id,
                                    "strategy": strategy,
                                    "repeat": repeat,
                                    "mutant_id": mutant.mutant_id,
                                    "error": str(exc),
                                })
                                continue
                            for test in tests:
                                input_text = test["input"]
                                if input_text in generated:
                                    duplicate_tests += 1
                                    continue
                                if len(generated) >= self.config.max_generated_tests:
                                    break
                                generated.append(input_text)

                    seen = set(initial_inputs)
                    final_killed = initial_killed
                    for input_text in generated:
                        if input_text in seen:
                            duplicate_tests += 1
                            continue
                        seen.add(input_text)
                        _append_jsonl(generated_path, {
                            "program_id": program_id,
                            "strategy": strategy,
                            "repeat": repeat,
                            "input": input_text,
                        })
                        try:
                            expected = oracle(input_text)
                            valid = True
                        except (ValueError, IndexError, TypeError):
                            valid = False
                        if not valid:
                            invalid_tests += 1
                            continue
                        valid_tests += 1
                        original = self.sandbox.compile_and_run(source, input_text)
                        if original.status != "ok":
                            continue
                        if str(original.stdout).strip() != str(expected).strip():
                            continue
                        for mutant in mutants:
                            if mutant.status.value == "killed":
                                continue
                            result = evaluate_mutant(mutant, source, self.sandbox, oracle, [input_text])
                            if result["status"].value == "killed":
                                mutant.status = result["status"]
                                final_killed += 1
                        _append_jsonl(evaluations_path, {
                            "program_id": program_id,
                            "strategy": strategy,
                            "repeat": repeat,
                            "input": input_text,
                            "expected": str(expected),
                        })

                    final_score = mutation_score(final_killed, denominator)
                    unresolved = sum(mutant.status.value == "unresolved" for mutant in mutants)
                    rows.append({
                        "program_id": program_id,
                        "strategy": strategy,
                        "repeat": repeat,
                        "initial_mutation_score": round(initial_score, 6),
                        "final_mutation_score": round(final_score, 6),
                        "delta_mutation_score": round(delta(final_score, initial_score), 6),
                        "killed_initial": initial_killed,
                        "killed_final": final_killed,
                        "additional_killed": final_killed - initial_killed,
                        "valid_tests": valid_tests,
                        "invalid_tests": invalid_tests,
                        "duplicate_tests": duplicate_tests,
                        "llm_requests": llm_requests,
                        **usage,
                        "generation_seconds": round(time.monotonic() - generation_started, 6),
                        "unresolved_mutants": unresolved,
                        "detected_per_1000_tokens": (
                            round((final_killed - initial_killed) * 1000 /
                                  (usage["prompt_eval_count"] + usage["eval_count"]), 6)
                            if strategy != "S4" and usage["prompt_eval_count"] + usage["eval_count"] > 0
                            else None
                        ),
                    })
                    marker.write_text("completed", encoding="utf-8")

        with metrics_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=metric_fields)
            writer.writeheader()
            writer.writerows(rows)
        summary_rows = {row["program_id"] + ":" + row["strategy"]: row for row in rows}
        (self.run_dir / "summary.csv").write_text(
            metrics_path.read_text(encoding="utf-8"), encoding="utf-8"
        )
        (self.run_dir / "summary.json").write_text(
            json.dumps(summary_rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (self.run_dir / "config.yaml").write_text(
            yaml.safe_dump(self.config.model_dump(), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return self.run_dir
