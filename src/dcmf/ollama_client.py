from __future__ import annotations

import json
import time
import urllib.request
import urllib.error
from typing import Any
from .config import OllamaConfig
from .schemas import OllamaUsage


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, config: OllamaConfig):
        self.config = config

    def generate(self, prompt: str) -> tuple[list[dict[str, str]], OllamaUsage, dict[str, Any]]:
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": self.config.temperature,
                "seed": self.config.seed,
                "num_predict": self.config.num_predict,
                "num_ctx": self.config.num_ctx,
            },
        }
        last_error: Exception | None = None
        started = time.monotonic()
        for attempt in range(self.config.retries + 1):
            try:
                request = urllib.request.Request(
                    f"{self.config.host.rstrip('/')}/api/generate",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                    raw = response.read().decode("utf-8")
                result = json.loads(raw)
                usage = OllamaUsage(
                    prompt_eval_count=result.get("prompt_eval_count"),
                    eval_count=result.get("eval_count"),
                    prompt_eval_duration=result.get("prompt_eval_duration"),
                    eval_duration=result.get("eval_duration"),
                    total_duration=result.get("total_duration"),
                    load_duration=result.get("load_duration"),
                )
                text = result.get("response", "")
                try:
                    parsed = json.loads(text)
                except json.JSONDecodeError as exc:
                    raise OllamaError(f"invalid JSON response: {exc}") from exc
                test_cases = parsed.get("test_cases")
                if not isinstance(test_cases, list):
                    raise OllamaError("response does not contain a test_cases array")
                tests = []
                for item in test_cases:
                    if isinstance(item, dict) and isinstance(item.get("input"), str):
                        tests.append({"input": item["input"]})
                return tests, usage, {
                    "duration_seconds": time.monotonic() - started,
                    "attempt": attempt + 1,
                    "raw_response": text,
                }
            except (OllamaError, json.JSONDecodeError, urllib.error.URLError) as exc:
                last_error = exc
        raise OllamaError(f"Ollama generation failed after {self.config.retries + 1} attempts: {last_error}")

    def check(self) -> dict[str, Any]:
        request = urllib.request.Request(f"{self.config.host.rstrip('/')}/api/tags")
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))
