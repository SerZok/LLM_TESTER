def evaluate(input_text: str) -> str:
    amount, member = map(int, input_text.split())
    if not 0 <= amount <= 1000 or member not in (0, 1):
        raise ValueError("outside domain")
    return str(20 * (amount >= 500) + 10 * member)
