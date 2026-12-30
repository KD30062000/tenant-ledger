import re
from datetime import date

from django.utils import timezone


def parse_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected YYYY-MM-DD")
    day = date.fromisoformat(value)
    if day > timezone.localdate():
        raise ValueError("Future date")
    return day


def get_month_date_range(month):
    """Return the inclusive start and exclusive end of a reporting month."""
    start = parse_date(month + "-01")
    if start.month == 12:
        return start, date(start.year + 1, 1, 1)
    return start, date(start.year, start.month + 1, 1)
