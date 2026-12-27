"""Date and month helpers used across PennyWise."""

from __future__ import annotations

import calendar
from datetime import date, datetime

MONTH_NAMES = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def month_key(value: date | datetime | str) -> str:
    """Return the canonical ``YYYY-MM`` key for a date-like value."""
    if isinstance(value, str):
        return parse_month(value).strftime("%Y-%m")
    return value.strftime("%Y-%m")


def parse_month(month: str) -> date:
    """Parse a ``YYYY-MM`` string into the first day of that month."""
    if not isinstance(month, str):
        raise ValueError("Month must be a string in YYYY-MM format.")
    try:
        parsed = datetime.strptime(month.strip(), "%Y-%m")
    except ValueError as exc:
        raise ValueError("Month must use YYYY-MM format (for example 2026-12).") from exc
    return parsed.date()


def format_month(month: str, short: bool = False) -> str:
    """Format ``YYYY-MM`` as ``December 2026`` or ``Dec 2026``."""
    first = parse_month(month)
    names = MONTH_SHORT if short else MONTH_NAMES
    return f"{names[first.month - 1]} {first.year}"


def format_month_day(value: date, short_month: bool = True) -> str:
    """Format a date like ``Dec 18`` (or ``December 18``)."""
    names = MONTH_SHORT if short_month else MONTH_NAMES
    return f"{names[value.month - 1]} {value.day}"


def shift_month(month: str, delta: int) -> str:
    """Move a ``YYYY-MM`` month forward or backward by ``delta`` months."""
    first = parse_month(month)
    index = first.year * 12 + (first.month - 1) + delta
    year, month_index = divmod(index, 12)
    return f"{year:04d}-{month_index + 1:02d}"


def month_bounds(month: str) -> tuple[date, date]:
    """Return the first and last calendar day of ``YYYY-MM``."""
    first = parse_month(month)
    last_day = calendar.monthrange(first.year, first.month)[1]
    return first, date(first.year, first.month, last_day)


def days_in_month(month: str) -> int:
    return calendar.monthrange(*map(int, month.split("-")))[1]


def last_n_months(end_month: str, count: int) -> list[str]:
    """Return ``count`` month keys ending at ``end_month``, oldest first."""
    return [shift_month(end_month, offset) for offset in range(-(count - 1), 1)]


def today_month() -> str:
    return date.today().strftime("%Y-%m")


def clamp_day(month: str, day: int) -> date:
    """Return a valid date in ``month``, clamping the day to the month length."""
    first = parse_month(month)
    last_day = calendar.monthrange(first.year, first.month)[1]
    return date(first.year, first.month, max(1, min(day, last_day)))
