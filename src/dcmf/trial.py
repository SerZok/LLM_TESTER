"""One independent trial under shared proposal, execution and request caps."""

import json
import time
from collections import Counter
from itertools import islice
from math import ceil

from .differential import analysis, build_context
from .domains import boundaries, complexity, normalize, sample
from .metrics import mutation_score
from .ollama_client import OllamaError
from .prompts import prompt_for_strategy

ERRORS = ("timeout", "infrastructure_error", "compilation_error", "runtime_error")


class Trial:
    def __init__(self, runner, b, strategy, repeat, budget):
        self.runner = runner
        self.b = b
        self.cfg = runner.config
        self.strategy = strategy
        self.budget = budget
        self.seed = self.cfg.ollama.seed + (repeat - 1) * self.cfg.max_requests
        self.counts = Counter()
        self.seen = set(b.inputs)
        self.killed = set()
        self.failed = set()
        self.history = []
        self.generation = 0.0
        self.stage = ""

    def emit(self, kind, data):
        self.runner.emit(kind, {"stage": self.stage, **data})

    def remaining(self):
        return [m for m in self.b.survivors if m.mutant_id not in self.killed]

    def can_execute(self):
        cap = self.cfg.max_executions
        return (
            cap is None or self.counts["executions"] + 1 + len(self.remaining()) <= cap
        )

    def execute(self, mutant, text, expected, feedback):
        def record(kind, data):
            self.emit(kind, {"proposal": self.counts["proposed_tests"], **data})
            feedback[data["mutant_id"] or "original"] = {
                "output": data["stdout"].strip(),
                "outcome": data["outcome"],
            }

        self.counts["executions"] += 1
        return self.b.evaluate(mutant, text, expected, record)

    def evaluate(self, item):
        c = self.counts
        c["proposed_tests"] += 1
        record = {"candidate": item}
        try:
            if not isinstance(item, dict) or set(item) != {"input"}:
                raise ValueError("invalid test schema")
            text = normalize(self.b.metadata, item["input"])
            expected = self.b.oracle(text)
        except (ValueError, TypeError):
            status = "invalid"
        else:
            status = "duplicate" if text in self.seen else "valid"
            self.seen.add(text)
        c[status + "_tests"] += 1
        record["status"] = status
        if status == "valid":
            if self.can_execute():
                results = record["results"] = {}
                self.execute(None, text, expected, results)
                for m in self.remaining():
                    outcome = self.execute(m, text, expected, results)
                    if outcome == "killed":
                        self.killed.add(m.mutant_id)
                    elif outcome != "survived":
                        c[outcome] += 1
                        self.failed.add(m.mutant_id)
            else:
                c["unexecuted_tests"] += 1
                record["skipped"] = "execution_limit"
        self.history.append(record)
        self.emit(
            "generated_tests",
            {
                **record,
                "proposal": c["proposed_tests"],
                "additional_killed": len(self.killed),
            },
        )

    def local(self, count):
        started = time.monotonic()
        if self.strategy == "S5":
            self.stage = "random"
            stream = sample(self.b.metadata, self.seed, count)
        else:
            self.stage = "boundary"
            stream = boundaries(self.b.metadata, self.b.source)
        batch = list(islice(stream, count))
        self.generation += time.monotonic() - started
        for text in batch:
            self.evaluate({"input": text})
        self.counts["local_proposals"] = len(batch)
        self.counts["local_executions"] = self.counts["executions"]

    def request(self, m, quota):
        cfg = self.cfg
        c = self.counts
        idx = c["llm_requests"]
        strategy = "S3" if self.strategy in ("S6", "S7") else self.strategy
        payload = json.loads(
            prompt_for_strategy(
                strategy,
                self.b.spec,
                self.b.source,
                self.b.initial,
                m,
                build_context(m),
            )
        )
        payload["rules"].append(f"Propose {quota} distinct new test cases.")
        if cfg.ollama.enforce_quota:
            payload["rules"].append(
                "Exclude every input from initial_tests. Try to reveal observable changes in output under mutations."
            )
        if self.strategy in ("S6", "S7"):
            facts = analysis(m, self.b.metadata)
            payload["analysis"] = {
                k: facts[k]
                for k in (
                    "input_ranges",
                    "dependencies",
                    "reachability_condition",
                    "propagation_condition",
                )
            }
            payload["target_id"] = m.mutant_id
        if self.strategy == "S6":
            payload["previous_tests"] = self.history
            payload["rules"].append(
                "Use the execution feedback. Avoid duplicate and invalid inputs. Return inputs only."
            )
        prompt = json.dumps(payload, ensure_ascii=False)
        req = {
            "request_prompt": prompt,
            "mutant_id": m.mutant_id,
            "quota": quota,
            "seed": self.seed + idx,
            "iteration": idx + 1,
        }
        c["llm_requests"] += 1
        try:
            tests, usage, info = self.runner.client.generate(
                prompt, self.seed + idx, quota
            )
        except OllamaError as exc:
            self.emit("requests", {**req, "error": str(exc)})
            c["request_errors"] += 1
            return []
        self.emit("requests", {**req, **info, "usage": usage.model_dump()})
        c.update({k: v for k, v in usage.model_dump().items() if v is not None})
        c["missing_usage"] += int(
            usage.prompt_eval_count is None or usage.eval_count is None
        )
        c["malformed_responses"] += int(info["malformed"])
        c["over_quota"] += max(0, len(tests) - quota)
        return tests[:quota]

    def model(self):
        self.stage = "llm"
        targets = [m for m in self.b.targets if m.mutant_id not in self.killed]
        slots = self.budget - self.counts["proposed_tests"]
        iterative = self.strategy == "S6"
        calls = min(
            self.cfg.max_requests,
            slots,
            self.cfg.max_iterations if iterative else len(targets),
        )
        for idx in range(calls):
            if not self.can_execute():
                break
            if iterative:
                targets = [m for m in targets if m.mutant_id not in self.killed]
            if not targets:
                break
            quota = ceil(slots / (calls - idx))
            slots -= quota
            started = time.monotonic()
            batch = self.request(targets[idx % len(targets)], quota)
            self.generation += time.monotonic() - started
            for item in batch:
                self.evaluate(item)

    def run(self):
        start = time.monotonic()
        if self.strategy in ("S4", "S5"):
            self.local(self.budget)
        elif self.strategy == "S7":
            self.local(max(1, int(self.budget * self.cfg.boundary_fraction)))
            self.model()
        else:
            self.model()
        return self.metrics(time.monotonic() - start)

    def metrics(self, duration):
        b = self.b
        c = self.counts
        before = mutation_score(b.killed, b.denominator)
        after = mutation_score(b.killed + len(self.killed), b.denominator)
        tokens = c["prompt_eval_count"] + c["eval_count"]
        complete = not (c["request_errors"] or self.failed - self.killed)
        fields = "proposed_tests valid_tests duplicate_tests invalid_tests executions unexecuted_tests local_proposals local_executions llm_requests request_errors malformed_responses missing_usage over_quota prompt_eval_count eval_count prompt_eval_duration eval_duration total_duration load_duration".split()
        return {
            **self.runner.key,
            "budget": self.budget,
            "seed": self.seed,
            "complexity": complexity(b.metadata),
            "complete": complete,
            "total_mutants": len(b.baseline),
            "denominator": b.denominator,
            "equivalent_mutants": b.equivalent,
            "targets": len(b.targets),
            "initial_mutation_score": before,
            "final_mutation_score": after,
            "delta_mutation_score": after - before,
            "killed_initial": b.killed,
            "killed_final": b.killed + len(self.killed),
            "additional_killed": len(self.killed),
            "remaining_mutants": len(self.remaining()),
            "unresolved_mutants": len(b.errors) + len(self.failed - self.killed),
            "errors": len(b.errors)
            + sum(c[k] for k in ERRORS)
            + c["request_errors"]
            + c["malformed_responses"],
            **{k: c[k] for k in [*fields, *ERRORS]},
            **{"initial_" + k: b.errors.count(k) for k in ERRORS},
            "generation_seconds": self.generation,
            "total_seconds": duration,
            "detected_per_1000_tokens": len(self.killed) * 1000 / tokens
            if tokens and complete and not c["missing_usage"]
            else None,
        }
