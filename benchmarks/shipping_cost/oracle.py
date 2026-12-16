def evaluate(input_text: str) -> str:
    (
        weight,
        distance,
    ) = map(int, input_text.split())
    if not (1 <= weight <= 50 and 0 <= distance <= 500):
        raise ValueError("outside domain")
    return str(100 + 50 * (weight >= 10) + 80 * (distance > 100))
