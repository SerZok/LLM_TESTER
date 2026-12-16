def evaluate(input_text: str) -> str:
    score = int(input_text.strip().split()[0])
    return "PASS" if score >= 60 else "FAIL"
