"""Input parsing/validation shared by every form.

Handlers call these helpers, so a bad keystroke becomes a
:class:`~app.desktop.domain.errors.ValidationError` with a friendly message
instead of an unhandled exception.
"""

from __future__ import annotations

import datetime as dt
from decimal import InvalidOperation

from app.desktop.domain.errors import ValidationError
from app.desktop.domain.money import Money


def require_text(raw: str, field: str) -> str:
    text = raw.strip()
    if not text:
        raise ValidationError(f"{field} is required.")
    return text


def parse_amount(raw: str, field: str = "Amount") -> Money:
    text = raw.strip().replace(",", "")
    if not text:
        raise ValidationError(f"{field} is required.")
    try:
        return Money.from_major(text)
    except (InvalidOperation, ValueError, ArithmeticError) as exc:
        raise ValidationError(f"{field} must be a number (got '{raw}').") from exc


def parse_optional_amount(raw: str, field: str = "Amount") -> Money | None:
    if not raw.strip():
        return None
    return parse_amount(raw, field)


def parse_positive_float(raw: str, field: str) -> float:
    text = raw.strip()
    if not text:
        raise ValidationError(f"{field} is required.")
    try:
        value = float(text)
    except ValueError as exc:
        raise ValidationError(f"{field} must be a number (got '{raw}').") from exc
    if value < 0:
        raise ValidationError(f"{field} must not be negative.")
    return value


def parse_optional_float(raw: str, field: str) -> float | None:
    if not raw.strip():
        return None
    return parse_positive_float(raw, field)


def parse_date(raw: str, field: str = "Date") -> dt.date:
    text = raw.strip()
    if not text:
        raise ValidationError(f"{field} is required.")
    try:
        return dt.date.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError(f"{field} must be YYYY-MM-DD (got '{raw}').") from exc


def parse_optional_date(raw: str, field: str = "Date") -> dt.date | None:
    if not raw.strip():
        return None
    return parse_date(raw, field)
