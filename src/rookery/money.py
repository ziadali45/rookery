"""Exact money handling: USD cents as integers, never floats.

Amounts arrive as decimal strings from the command line or import files.
Parsing uses :class:`decimal.Decimal` and refuses anything that is not a
whole number of cents, so ``10.005`` fails loudly instead of rounding.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from rookery.errors import InvalidInputError

_AMOUNT_RE = re.compile(r"^[+-]?(\d+)(\.\d+)?$")


def parse_cents(text: str, *, field: str = "amount") -> int:
    """Parse a decimal amount string into integer cents.

    Accepts ``12``, ``12.3``, ``12.34``, ``-5.00``. Refuses thousands
    separators, currency symbols, exponent notation, and any value with
    a fractional cent.
    """
    cleaned = text.strip()
    if not _AMOUNT_RE.match(cleaned):
        raise InvalidInputError(f"{field} is not a plain decimal amount: {text!r}")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise InvalidInputError(f"{field} is not a plain decimal amount: {text!r}") from None
    cents = value * 100
    if cents != cents.to_integral_value():
        raise InvalidInputError(f"{field} has a fractional cent and cannot be stored: {text!r}")
    return int(cents)


def format_cents(cents: int) -> str:
    """Format integer cents as a plain decimal string, e.g. ``-5.00``."""
    sign = "-" if cents < 0 else ""
    whole, remainder = divmod(abs(cents), 100)
    return f"{sign}{whole}.{remainder:02d}"


def split_cents(total: int, parts: int) -> list[int]:
    """Split ``total`` cents into ``parts`` shares differing by at most one.

    The remainder goes to the earliest shares, so the split is
    deterministic and the shares always sum back to ``total``.
    """
    if parts <= 0:
        raise InvalidInputError(f"cannot split an amount into {parts} parts")
    base, remainder = divmod(total, parts)
    return [base + 1 if index < remainder else base for index in range(parts)]


def require_non_negative(cents: int, *, field: str = "amount") -> int:
    if cents < 0:
        raise InvalidInputError(f"{field} must not be negative: {format_cents(cents)}")
    return cents


def require_positive(cents: int, *, field: str = "amount") -> int:
    if cents <= 0:
        raise InvalidInputError(f"{field} must be positive: {format_cents(cents)}")
    return cents
