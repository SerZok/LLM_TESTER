def evaluate(input_text: str) -> str:
    (
        state,
        event,
    ) = map(int, input_text.split())
    if not (0 <= state <= 2 and 0 <= event <= 1):
        raise ValueError("outside domain")
    return str(((1, 2, 2), (0, 0, 0))[event][state])
