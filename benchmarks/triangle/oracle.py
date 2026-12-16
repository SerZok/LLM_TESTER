def evaluate(input_text: str) -> str:
    a, b, c = sorted(map(int, input_text.split()))
    if a < 1 or c > 20:
        raise ValueError("side outside domain")
    if a + b <= c:
        return "INVALID"
    return {1: "EQUILATERAL", 2: "ISOSCELES", 3: "SCALENE"}[len({a, b, c})]
