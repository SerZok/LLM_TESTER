def evaluate(input_text: str) -> str:
    a, b, c = map(int, input_text.split())
    if a + b <= c or a + c <= b or b + c <= a:
        return "INVALID"
    if a == b == c:
        return "EQUILATERAL"
    if a == b or a == c or b == c:
        return "ISOSCELES"
    return "SCALENE"
