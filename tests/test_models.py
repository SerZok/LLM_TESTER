from pathlib import Path

import pytest

from dcmf.config import load_config


@pytest.mark.parametrize("profile", ["quick", "main"])
def test_7b_uses_same_protocol(profile):
    configs = Path(__file__).parents[1] / "configs"
    baseline = load_config(configs / f"{profile}.yaml")
    larger = load_config(configs / f"{profile}-7b.yaml")
    assert baseline.ollama.model == "qwen2.5-coder:1.5b"
    assert larger.ollama.model == "qwen2.5-coder:7b-instruct-q4_K_M"
    assert larger.ollama.num_ctx == 4096
    exceptions = {"run_name": True, "ollama": {"model", "timeout_seconds"}}
    assert baseline.model_dump(exclude=exceptions) == larger.model_dump(
        exclude=exceptions
    )
