def evaluate(input_text: str) -> str:
    n, key, *a = map(int, input_text.split())
    if not (
        1 <= n <= 8
        and len(a) == n
        and all(-9 <= x <= 9 for x in a)
        and -9 <= key <= 9
        and a == sorted(a)
    ):
        raise ValueError("array")
    return "YES" if key in a else "NO"
