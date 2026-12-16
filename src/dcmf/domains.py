"""Public input contracts. Verification examples are deliberately not imported."""

import itertools
import math
import random
import re
import string

from .oracle import canonical
from .strategies import deterministic_tests


def normalize(meta, text):
    if meta.get("kind") == "word":
        if not isinstance(text, str) or not re.fullmatch(
            "[a-zA-Z0-9]{1,16}", text.strip()
        ):
            raise ValueError("expected ASCII word")
        return text.strip() + "\n"
    return canonical(text)


def format_row(row):
    return " ".join(map(str, row)) + "\n"


def sample(meta, seed, count):
    rng = random.Random(seed)
    kind = meta.get("kind")
    program = meta["program_id"]
    for _ in range(count):
        values = [rng.randint(f["min"], f["max"]) for f in meta["input_ranges"]]
        if kind == "word":
            yield (
                "".join(rng.choices(string.ascii_letters + string.digits, k=values[0]))
                + "\n"
            )
            continue
        if program == "schedule_overlap":
            values[1] = rng.randint(values[0] + 1, 24)
            values[3] = rng.randint(values[2] + 1, 24)
        if program == "array_count" or kind in ("array", "sorted", "matrix"):
            n = values[0] * values[1] if kind == "matrix" else values[0]
            f = meta["input_ranges"][-1]
            items = [rng.randint(f["min"], f["max"]) for _ in range(n)]
            if kind == "sorted":
                items.sort()
            values = values[:-1] + items
        yield format_row(values)


def boundaries(meta, source):
    kind = meta.get("kind")
    p = meta["program_id"]
    if kind == "word":
        for n in (1, 3, 8, 10, 16, 2, 7, 9, 11):
            for prefix in ("A0", "a", "9"):
                yield (prefix + "a" * n)[:n] + "\n"
    elif kind in ("array", "sorted", "matrix"):
        for n in [1, 3, 2] if kind == "matrix" else [1, 8, 2, 7]:
            f = meta["input_ranges"][-1]
            for x in (0, f["min"], f["max"]):
                header = {"matrix": [n, n, x], "array": [n], "sorted": [n, x]}[kind]
                yield format_row(header + [x] * (n * n if kind == "matrix" else n))
    else:
        for item in deterministic_tests(meta, source):
            text = item["input"]
            if p == "schedule_overlap":
                a, b, c, d = map(int, text.split())
                if a >= b or c >= d:
                    continue
            yield text


def finite_domain(meta, limit):
    if meta.get("kind", "scalar") != "scalar" or meta["program_id"] == "array_count":
        return None
    axes = [range(f["min"], f["max"] + 1) for f in meta["input_ranges"]]
    if math.prod(map(len, axes)) > limit:
        return None
    return (format_row(row) for row in itertools.product(*axes))


def complexity(meta):
    # Independent input fields, maximum control depth, loops and coupled inputs.
    p = meta["program_id"]
    fields = len(meta["input_ranges"])
    depth = meta.get("depth", 2 if p in ("array_count", "triangle") else 1)
    loop = meta.get("loop", p == "array_count")
    coupled = meta.get("kind") in ("array", "sorted", "matrix") or p in (
        "array_count",
        "schedule_overlap",
    )
    points = int(fields >= 3) + int(depth >= 2) + int(loop) + int(coupled)
    return "basic" if points == 0 else "medium" if points <= 2 else "complex"
