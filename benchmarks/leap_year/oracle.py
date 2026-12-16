def evaluate(input_text: str) -> str:
    (year,) = map(int, input_text.split())
    if not (1600 <= year <= 2400):
        raise ValueError("outside domain")
    import calendar

    return "YES" if calendar.isleap(year) else "NO"
