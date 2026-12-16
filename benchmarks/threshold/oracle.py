def evaluate(input_text: str) -> str:
    (score,) = map(int, input_text.split())
    if not 0 <= score <= 100:
        raise ValueError("outside domain")
    return "PASS" if score >= 60 else "FAIL"
