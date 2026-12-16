def evaluate(input_text: str) -> str:
    x = int(input_text.strip().split()[0])
    return "IN" if 20 <= x <= 80 else "OUT"
