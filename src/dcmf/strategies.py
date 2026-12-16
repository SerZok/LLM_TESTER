from __future__ import annotations

import itertools
import random


def deterministic_tests(metadata: dict) -> list[dict[str, str]]:
    bounds = metadata.get("input_ranges", [])
    candidates: list[str] = []
    for item in bounds:
        if isinstance(item, dict) and "min" in item and "max" in item:
            minimum, maximum = int(item["min"]), int(item["max"])
            candidates.extend([minimum, maximum, minimum + 1, maximum - 1,
                               minimum - 1 if minimum > -(10**9) else minimum])
    # Keep values ordered and de-duplicate.
    values = sorted(set(v for v in candidates if v is not None))
    fields = max(1, len(bounds))
    tests = []
    for combo in itertools.product(values, repeat=fields) if fields <= 4 else itertools.product(values[:4], repeat=fields):
        tests.append({"input": " ".join(map(str, combo)) + "\n"})
        if len(tests) >= 100:
            break
    rng = random.Random(metadata.get("seed", 42))
    while len(tests) < min(20, len(tests) + 20):
        row = [rng.randint(int(r["min"]), int(r["max"])) for r in bounds] if bounds else [rng.randint(0, 100)]
        tests.append({"input": " ".join(map(str, row)) + "\n"})
    return list({x["input"]: x for x in tests}.values())
