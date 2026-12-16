def evaluate(input_text: str) -> str:
    s = input_text.strip()
    if not (s.isascii() and s.isalnum() and 1 <= len(s) <= 16):
        raise ValueError("word")
    return "YES" if s[0].isalpha() and 3 <= len(s) <= 10 else "NO"
