def evaluate(input_text: str) -> str:
    (x,) = map(int, input_text.split())
    if not 0 <= x <= 100:
        raise ValueError("outside domain")
    return "IN" if 20 <= x <= 80 else "OUT"
