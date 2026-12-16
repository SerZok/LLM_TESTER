def evaluate(input_text: str) -> str:
    r, c, key, *a = map(int, input_text.split())
    if not (
        1 <= r <= 3
        and 1 <= c <= 3
        and len(a) == r * c
        and all(-5 <= x <= 5 for x in [key, *a])
    ):
        raise ValueError("matrix")
    return str(a.count(key))
