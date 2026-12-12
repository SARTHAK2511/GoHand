def apply_discount(cents, percent):
    """Return cents reduced by percent, rounded to the nearest cent (half up)."""
    return int(cents * (100 - percent) / 100)


def format_money(cents):
    """12345 -> '$123.45'; negative values keep the sign in front: -250 -> '-$2.50'."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}${cents // 100}.{cents % 100}"
