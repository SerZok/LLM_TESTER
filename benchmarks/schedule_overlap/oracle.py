def evaluate(input_text: str) -> str:
    (
        a,
        b,
        c,
        d,
    ) = map(int, input_text.split())
    if not (0 <= a <= 23 and 1 <= b <= 24 and 0 <= c <= 23 and 1 <= d <= 24):
        raise ValueError("outside domain")
    if a >= b or c >= d:
        raise ValueError("interval")
    return "YES" if max(a, c) < min(b, d) else "NO"
