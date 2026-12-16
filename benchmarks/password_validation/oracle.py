def evaluate(input_text: str) -> str:
    s = input_text.strip()
    if not (s.isascii() and s.isalnum() and 1 <= len(s) <= 16):
        raise ValueError("word")
    return (
        "YES"
        if len(s) >= 8 and any(c.isupper() for c in s) and any(c.isdigit() for c in s)
        else "NO"
    )
