def evaluate(input_text: str) -> str:
    (
        balance,
        amount,
        limit,
    ) = map(int, input_text.split())
    if not (0 <= balance <= 1000 and 1 <= amount <= 1000 and 1 <= limit <= 500):
        raise ValueError("outside domain")
    return str(balance - amount) if amount <= min(balance, limit) else "DENIED"
