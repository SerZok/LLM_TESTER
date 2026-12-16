from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Callable


def load_oracle(path: str | Path) -> Callable:
    path = Path(path)
    spec = importlib.util.spec_from_file_location(f"dcmf_oracle_{path.parent.name}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load oracle: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    oracle = getattr(module, "evaluate", None)
    if not callable(oracle):
        raise RuntimeError(f"oracle.py must define evaluate(input_text): {path}")
    return oracle


def normalize_output(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())
