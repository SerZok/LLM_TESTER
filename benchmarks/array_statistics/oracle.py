def evaluate(input_text: str) -> str:
    n, *a = map(int, input_text.split())
    if not (1 <= n <= 8 and len(a) == n and all(-9 <= x <= 9 for x in a)):
        raise ValueError("array")
    return f"{sum(a)} {sum(x > 0 for x in a)}"
