import itertools
import re


def deterministic_tests(metadata: dict, source: str = ""):
    bounds = metadata["input_ranges"]
    if metadata["program_id"] == "array_count":
        rows = (
            (len(xs), pivot, *xs)
            for pivot in [0, -100, 100]
            for xs in [(), (pivot,), (-100, 0, 100), (pivot,) * 20]
        )
    else:
        axes = []
        for field in bounds:
            lo, hi = field["min"], field["max"]
            constants = re.findall(
                rf"\b{field['name']}\s*(?:>=|<=|==|!=|>|<)\s*(-?\d+)", source
            )
            values = [int(c) + d for d in (0, -1, 1) for c in constants] + [
                lo,
                hi,
                lo + 1,
                hi - 1,
                (lo + hi) // 2,
            ]
            axes.append(list(dict.fromkeys(x for x in values if lo <= x <= hi)))
        rows = itertools.product(*axes)
    return [{"input": " ".join(map(str, row)) + "\n"} for row in rows]
