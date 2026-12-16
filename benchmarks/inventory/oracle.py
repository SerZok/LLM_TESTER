def evaluate(input_text: str) -> str:
    (
        stock,
        incoming,
        order,
    ) = map(int, input_text.split())
    if not (0 <= stock <= 100 and 0 <= incoming <= 100 and 1 <= order <= 200):
        raise ValueError("outside domain")
    return "SHORT" if order - stock > incoming else str(stock + incoming - order)
