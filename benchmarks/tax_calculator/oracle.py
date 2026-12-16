def evaluate(input_text: str) -> str:
    (income,) = map(int, input_text.split())
    if not (0 <= income <= 100000):
        raise ValueError("outside domain")
    return str((min(4000, max(0, income - 1000)) + 2 * max(0, income - 5000)) // 10)
