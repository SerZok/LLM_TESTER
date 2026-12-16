from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

from .config import OllamaConfig
from .schemas import OllamaUsage


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, config: OllamaConfig):
        self.config = config

    def generate(
        self, prompt: str, seed: int, quota: int
    ) -> tuple[list[dict[str, str]], OllamaUsage, dict[str, Any]]:
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": False,
            "format": {
                "type": "object",
                "required": ["test_cases"],
                "properties": {
                    "test_cases": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["input"],
                            "properties": {"input": {"type": "string"}},
                        },
                    }
                },
            },
            "options": {
                "temperature": self.config.temperature,
                "seed": seed,
                "num_predict": self.config.num_predict,
                "num_ctx": self.config.num_ctx,
            },
        }
        if self.config.enforce_quota:
            payload["format"]["properties"]["test_cases"].update(
                minItems=quota, maxItems=quota
            )
        started = time.monotonic()
        request = urllib.request.Request(
            f"{self.config.host.rstrip('/')}/api/generate",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self.config.timeout_seconds
            ) as response:
                result = json.load(response)
        except (ValueError, OSError) as exc:
            raise OllamaError(str(exc)) from exc
        if not isinstance(result, dict) or not result.get("done"):
            raise OllamaError(f"incomplete response: {result}")
        usage = OllamaUsage.model_validate(result)
        text = result.get("response", "")
        try:
            parsed = json.loads(text)
        except (TypeError, ValueError):
            parsed = None
        tests = parsed.get("test_cases") if isinstance(parsed, dict) else None
        malformed = not isinstance(tests, list)
        return (
            ([] if malformed else tests),
            usage,
            {
                "duration_seconds": time.monotonic() - started,
                "raw_response": text,
                "done_reason": result.get("done_reason"),
                "malformed": malformed,
            },
        )

    def check(self) -> dict[str, Any]:
        request = urllib.request.Request(f"{self.config.host.rstrip('/')}/api/tags")
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))
