"""Small formatting helpers shared by the UI, charts and reports."""

from __future__ import annotations


def format_money(
    value: float,
    symbol: str = "$",
    decimals: int = 2,
    signed: bool = False,
) -> str:
    """Format ``1234.5`` as ``$1,234.50``; negatives keep the sign before the symbol."""
    amount = float(value)
    sign = "-" if amount < 0 else ("+" if signed and amount > 0 else "")
    return f"{sign}{symbol}{abs(amount):,.{decimals}f}"


def format_number(value: float, decimals: int = 0) -> str:
    return f"{float(value):,.{decimals}f}"


def compact_money(value: float, symbol: str = "$") -> str:
    """Format large axis and bar-label values compactly, e.g. ``$5.3k``."""
    amount = float(value)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    if absolute >= 1_000_000:
        number = f"{absolute / 1_000_000:.1f}".rstrip("0").rstrip(".")
        return f"{sign}{symbol}{number}M"
    if absolute >= 1_000:
        number = f"{absolute / 1_000:.1f}".rstrip("0").rstrip(".")
        return f"{sign}{symbol}{number}k"
    return f"{sign}{symbol}{absolute:,.0f}"


def format_percent(value: float, decimals: int = 1, signed: bool = False) -> str:
    amount = float(value)
    sign = "+" if signed and amount > 0 else ""
    return f"{sign}{amount:.{decimals}f}%"


def initials_for(name: str) -> str:
    """One-letter monogram for category badges."""
    clean = (name or "?").strip()
    return clean[0].upper() if clean else "?"
