def evaluate(input_text: str) -> str:
    parts = list(map(int, input_text.split()))
    n, threshold = parts[:2]
    values = parts[2:2 + n]
    return str(sum(value >= threshold for value in values))
