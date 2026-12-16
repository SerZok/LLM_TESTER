def evaluate(input_text: str) -> str:
    (
        role,
        owner,
        active,
    ) = map(int, input_text.split())
    if not (0 <= role <= 2 and 0 <= owner <= 1 and 0 <= active <= 1):
        raise ValueError("outside domain")
    return "YES" if active and (role, owner) in {(2, 0), (2, 1), (1, 1)} else "NO"
