from datetime import date
from decimal import ROUND_HALF_UP, Decimal

TWO_PLACES = Decimal("0.01")


def parse_iso_date(value):
    """YYYY-MM-DD to a date, or None if the text is not a valid date (including impossible dates)."""
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def money(value) -> Decimal:
    """Round a monetary value to 2 decimal places (half-up)."""
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
