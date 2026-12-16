def evaluate(input_text: str) -> str:
    amount, is_member = map(int, input_text.split())
    if amount >= 500 and is_member == 1:
        discount = 30
    elif amount >= 500:
        discount = 20
    elif is_member == 1:
        discount = 10
    else:
        discount = 0
    return str(discount)
