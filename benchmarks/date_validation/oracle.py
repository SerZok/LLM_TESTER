def evaluate(input_text: str) -> str:
    (
        year,
        month,
        day,
    ) = map(int, input_text.split())
    if not (1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31):
        raise ValueError("outside domain")
    import calendar

    return "YES" if day <= calendar.monthrange(year, month)[1] else "NO"
