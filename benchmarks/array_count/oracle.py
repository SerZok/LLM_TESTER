def evaluate(input_text: str) -> str:
    n, threshold, *values = map(int, input_text.split())
    if (
        not 0 <= n <= 20
        or len(values) != n
        or any(abs(x) > 100 for x in [threshold, *values])
    ):
        raise ValueError("invalid array")
    return str(n - sum(x < threshold for x in values))
